"""独立单卡 LoRA 训练入口；不修改历史 TypedTrainer 或默认学生。

每个微批次是一题的正计划、QA及可选负计划。梯度累积按题平均，而各题内部
四种正监督各自归一；记录成功反向传播的真实曝光及负链额外计算量。
"""
from collections import Counter
import json
import math
from pathlib import Path
import random

from .data import digest
from .domain_supervision import require,validate_record,IsolationIndex
from .domain_objective import encode_episode,episode_loss


def checkpoint_identity(path):
    """配置与权重都绑定；逐块读文件，避免一次占用大块CPU内存。"""
    import hashlib
    result={}
    for name in ['adapter_config.json','adapter_model.safetensors']:
        h=hashlib.sha256()
        with (Path(path)/name).open('rb') as stream:
            for block in iter(lambda:stream.read(8*1024*1024),b''):h.update(block)
        result[name]=h.hexdigest()
    return result


def prepare_data(records, cfg, tokenizer, blocked_samples, *, seed=42, supervised_token_budget=None):
    """完整题级筛选与批次对齐，不截短 target；拒绝混任务和重复来源。"""
    require(bool(records) and bool(blocked_samples),'Records and explicit held-out registry required')
    blocked_samples=blocked_samples if isinstance(blocked_samples,IsolationIndex) else IsolationIndex(blocked_samples)
    datasets={r['sample']['dataset'] for r in records};groups={r['group'] for r in records}
    require(len(datasets)==len(groups)==1,'Independent per-dataset/group training required')
    require(len({r.get('domain_wire_format','full-v1') for r in records})==1,'Mixed domain wire formats')
    seen=set();episodes=[];failures=[]
    for record in records:
        validate_record(record,cfg,blocked_samples)
        sample=record['sample'];key=(sample['dataset'],sample['id'])
        require(key not in seen,'Duplicate training source');seen.add(key)
        try: episodes.append(encode_episode(record,tokenizer))
        except ValueError as exc:
            # 只把明确预算超限记为数据流失，任何其他编码错误中止预检。
            if 'over budget' not in str(exc): raise
            failures.append({'dataset':key[0],'id':key[1],'error':str(exc)})
    require(bool(episodes),'No complete episode fits actual tokenizer budget')
    random.Random(seed).shuffle(episodes)
    # 固定完整16题批次；最后一批可重复开头来源，曝光须如实记账。
    episodes += [episodes[i%len(episodes)] for i in range((-len(episodes))%16)]
    positive_tokens=lambda e:sum(e[k]['target_tokens'] for k in ['positive','qa'])
    if supervised_token_budget is not None:
        require(type(supervised_token_budget) is int and supervised_token_budget>0,'Positive whole-episode token budget required')
        retained=[];tokens=0
        for start in range(0,len(episodes),16):
            batch=episodes[start:start+16];cost=sum(positive_tokens(e) for e in batch)
            if tokens+cost>supervised_token_budget:break
            retained+=batch;tokens+=cost
        episodes=retained
        require(bool(episodes),'Token budget cannot fit one whole optimizer batch')
    exposures=Counter(tuple(e['source_key']) for e in episodes)
    stats={'attempted_sources':len(records),'over_budget':failures,'retained_unique_sources':len(exposures),
           'episodes_per_epoch':len(episodes),'optimizer_steps_per_epoch':len(episodes)//16,
           'positive_target_tokens':sum(positive_tokens(e) for e in episodes),
           'negative_target_tokens':sum(e['negative']['target_tokens'] for e in episodes if e['negative']),
           'all_forward_input_tokens':sum(e[k]['prompt_tokens'] for e in episodes for k in ['positive','qa','negative'] if e[k]),
           'source_exposure':[{'dataset':k[0],'id':k[1],'episodes':v} for k,v in sorted(exposures.items())],
           'sequence_hash':digest(episodes),'seed':seed,'token_budget':supervised_token_budget}
    stats['positive_component_tokens']=dict(Counter(part for e in episodes for branch in ['positive','qa']
        for part in e[branch]['parts'] if part))
    stats['contrastive_scored_tokens']=sum(sum(e[k]['score_mask']) for e in episodes if e['negative'] for k in ['positive','negative'])
    return episodes,stats


def common_sources(matrix, cfg, tokenizer, blocked_samples, attempts):
    """先取五组真实预算共同交集，避免短目标基线与行域组悄悄换训练来源。"""
    from .domain_supervision import GROUPS
    require(set(matrix)==set(GROUPS),'All five source-matched arms required')
    require(len({r.get('domain_wire_format','full-v1') for g in GROUPS for r in matrix[g]})==1,'Mixed domain wire formats')
    index=blocked_samples if isinstance(blocked_samples,IsolationIndex) else IsolationIndex(blocked_samples)
    identities=lambda rows:[(r['sample']['dataset'],r['sample']['id']) for r in rows]
    keys=identities(matrix['B0'])
    require(len(set(keys))==len(keys) and all(identities(matrix[g])==keys for g in GROUPS),'Five-group source pool differs')
    failures=[];eligible=set(keys)
    for group in GROUPS:
        for record in matrix[group]:
            validate_record(record,cfg,index)
            try:encode_episode(record,tokenizer)
            except ValueError as exc:
                if 'over budget' not in str(exc):raise
                key=(record['sample']['dataset'],record['sample']['id']);eligible.discard(key)
                failures.append({'group':group,'dataset':key[0],'id':key[1],'error':str(exc)})
    filtered={g:[r for r in matrix[g] if (r['sample']['dataset'],r['sample']['id']) in eligible] for g in GROUPS}
    require(type(attempts) is int and attempts>=len(keys)>0,'Original attempt denominator required')
    report={'original_attempts':attempts,'approved_pairs':len(keys),'common_fit_sources':len(eligible),
            'common_source_ids_hash':digest(sorted(eligible)),'budget_failures':failures,
            'common_source_gate_passed':len(eligible)/attempts>=.7 if attempts==100 else bool(eligible),
            'new_generation':False}
    return filtered,report


def trainer_class():
    """延迟加载可选训练依赖；普通单设备 Accelerate 下显式题级累积平均。"""
    from transformers import Trainer
    class DomainTrainer(Trainer):
        def compute_loss(self,model,inputs,return_outputs=False,**kwargs):
            require(not return_outputs,'Prediction logits are not concatenated across episode branches')
            episodes=inputs['episodes'];losses=[]
            for episode in episodes:
                loss,parts=episode_loss(model,episode)
                losses.append(loss)
                self.last_loss_parts={k:float(v.detach()) for k,v in parts.items()}
            return sum(losses)/len(losses)

        def training_step(self,model,inputs,num_items_in_batch=None):
            require(not self.use_apex and not self.is_deepspeed_enabled and self.args.n_gpu<=1,
                    'Only ordinary single-device accumulation supported')
            model.train()
            if hasattr(self.optimizer,'train'):self.optimizer.train()
            with self.compute_loss_context_manager():loss=self.compute_loss(model,inputs)
            require(bool(loss.isfinite()),'Nonfinite training loss')
            divisor=self.accelerator.gradient_accumulation_steps
            self.accelerator.backward(loss*divisor/self.args.gradient_accumulation_steps)
            if not hasattr(self,'actual_exposure'):self.actual_exposure=Counter();self.actual_tokens=Counter();self.loss_parts_history=[]
            self.loss_parts_history.append(dict(self.last_loss_parts))
            for e in inputs['episodes']:
                self.actual_exposure[tuple(e['source_key'])]+=1
                for branch in ['positive','qa','negative']:
                    if e[branch]:self.actual_tokens[branch]+=e[branch]['target_tokens']
            return loss.detach()/self.args.gradient_accumulation_steps
    return DomainTrainer


def train(records, cfg, tokenizer, blocked_samples, config, output, *, matrix=None, attempts=None):
    """先验收数据再加载单卡 BF16 3B；已有训练目录拒绝自动重跑。"""
    import torch
    from transformers import AutoModelForCausalLM,TrainingArguments,set_seed
    from peft import LoraConfig,get_peft_model
    output=Path(output)
    require(not output.exists(),'Existing model directory; inspect original process, do not restart')
    require(torch.cuda.is_available() and torch.cuda.device_count()==1,'Exactly one visible CUDA GPU required')
    expected={'lora_rank':32,'lora_alpha':64,'learning_rate':.0001,'micro_batch':1,'gradient_accumulation_steps':16,
              'contrastive_margin':.2,'contrastive_weight':.1,'max_input_tokens':3584,'max_new_tokens':512,
              'rl_enabled':False,'model_summaries':False,'metadata_policy':'warning-only'}
    require(all(config.get(k)==v for k,v in expected.items()),'Frozen training hyperparameters differ')
    require(config.get('seed') in {42,43,44} and config.get('max_epochs') in {1,2,3},'Seed/epoch outside registered matrix')
    require(config.get('initial_adapter') is None,'Independent adapters must start from same base')
    require(all(r.get('domain_wire_format','full-v1')==config.get('domain_wire_format','full-v1') for r in records),
            'Config/records domain wire format differs')
    require(matrix is not None and matrix[records[0]['group']]==records,'Shared five-group matrix required')
    filtered,common=common_sources(matrix,cfg,tokenizer,blocked_samples,attempts)
    require(common['common_source_gate_passed'],'Common-source actual-token qualification below pilot gate')
    records=filtered[records[0]['group']]
    episodes,stats=prepare_data(records,cfg,tokenizer,blocked_samples,seed=config['seed'],
                               supervised_token_budget=config.get('target_supervised_tokens'))
    output.mkdir(parents=True,exist_ok=False)
    save=lambda name,value:(output/name).write_text(json.dumps(value,indent=2,ensure_ascii=False),encoding='utf-8')
    save('training_config.json',config);save('preflight.json',dict(stats,common_sources=common))
    set_seed(config['seed'])
    model=AutoModelForCausalLM.from_pretrained(config['model'],local_files_only=True,torch_dtype=torch.bfloat16)
    model.config.use_cache=False
    model=get_peft_model(model,LoraConfig(task_type='CAUSAL_LM',r=32,lora_alpha=64,lora_dropout=.05,target_modules='all-linear'))
    model.enable_input_require_grads()
    arguments=TrainingArguments(output_dir=str(output),num_train_epochs=config['max_epochs'],
        per_device_train_batch_size=1,gradient_accumulation_steps=16,learning_rate=.0001,bf16=True,
        gradient_checkpointing=True,logging_steps=1,save_strategy='epoch',save_total_limit=3,
        remove_unused_columns=False,report_to=[],seed=config['seed'])
    trainer=trainer_class()(model=model,args=arguments,train_dataset=episodes,
                            data_collator=lambda batch:{'episodes':batch})
    # 保存启动身份与计划预算；失败也保留原目录，不自动 resume。
    trainer.train()
    require(trainer.state.global_step==stats['optimizer_steps_per_epoch']*config['max_epochs'],'Actual optimizer steps differ')
    actual=[{'dataset':k[0],'id':k[1],'episodes':v} for k,v in sorted(trainer.actual_exposure.items())]
    expected_exposure=[dict(r,episodes=r['episodes']*config['max_epochs']) for r in stats['source_exposure']]
    require(actual==expected_exposure,'Successful-backward exposure differs')
    for branch in ['positive','qa','negative']:
        expected_tokens=sum(e[branch]['target_tokens'] for e in episodes if e[branch])*config['max_epochs']
        require(trainer.actual_tokens[branch]==expected_tokens,'Actual target token exposure differs')
    for log in trainer.state.log_history:
        require(all(math.isfinite(log[k]) for k in ['loss','grad_norm','train_loss'] if k in log),'Nonfinite training history')
    require(all(torch.isfinite(p).all().item() for p in model.parameters() if p.requires_grad),'Nonfinite adapter')
    trainer.save_model(str(output/'final'));tokenizer.save_pretrained(output/'final')
    save('training_history.json',trainer.state.log_history)
    save('loss_parts_history.json',trainer.loss_parts_history)
    save('verification.json',{'passed':True,'steps':trainer.state.global_step,'epoch':trainer.state.epoch,
         'actual_exposure':actual,'actual_target_tokens':dict(trainer.actual_tokens),'last_loss_parts':trainer.last_loss_parts,
         'gradient_normalization':'explicit-episode-mean-v1','default_changed':False,
         'checkpoints':{p.name:checkpoint_identity(p) for p in [*sorted(output.glob('checkpoint-*')),output/'final']},
         'checkpoint_selection':'pending original development evaluation'})
    return stats
