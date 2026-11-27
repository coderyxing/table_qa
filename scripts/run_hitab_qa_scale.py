"""独立HiTab官方QA数据规模对照：4096来源、2epoch、固定最终512步。

不续训旧适配器，不训练教师链；只在原开发100题复用原计划作一次QA。
全部阶段核对独立冻结源码与输入，训练或评测失败时保留现场。
"""
import argparse
import math
from pathlib import Path
import subprocess

from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.hitab_training import official_qa_record
from scripts.run_accuracy_study import cfg
from scripts.run_fixed_context_qa import load, save, sha, require


def inputs(root):
    """每次核验实际执行文件与登记文件；禁止同路径替换权重或记录续跑。"""
    p = load(root/'protocol.json')
    body = dict(p);expected = body.pop('protocol_hash')
    require(digest(body)==expected, 'Scale protocol differs')
    source = Path(__file__).resolve().parents[1]
    manifest = load(root/'source/source-manifest.json')
    require(digest(manifest)==p['source_manifest_hash'], 'Source manifest differs')
    for name,value in manifest.items():require(sha(source/name)==value, 'Executed source differs: '+name)
    for name,value in p['files'].items():require(sha(root/name)==value, 'Frozen input differs: '+name)
    records = read_jsonl(root/'records.jsonl')
    samples = read_jsonl(root/'sources.jsonl')
    config = load(root/'train-config.json')
    require(len(records)==len(samples)==4096 and len({s['id'] for s in samples})==4096, '4096 distinct sources required')
    require(all(s['dataset']=='hitab' and s['split']=='train' for s in samples), 'Official HiTab train only')
    require(all(not r['teacher_chain_supervision'] for r in records), 'No chain supervision allowed')
    require(config['max_epochs']==2 and config['seed']==42 and config['micro_batch']==1
            and config['gradient_accumulation_steps']==16 and 'initial_adapter' not in config,
            'Frozen training settings differ')
    return p, config, records, samples


def freeze(root, raw):
    """服务器CPU重建官方来源、隔离及全部编码，核对原512记录前缀。"""
    from transformers import AutoTokenizer
    from tableqa.hitab import HiTabSource, fingerprints
    from tableqa.training import prepare_training_data
    from scripts.download_hitab import verify_bytes
    p, config, records, samples = inputs(root)
    require(not (root/'server-preflight.json').exists(), 'Preserve prior server preflight')
    for name,value in p['base_files'].items():require(sha(Path(config['model'])/name)==value, 'Base model differs')
    for entry in p['official_download_manifest']['files']:
        verify_bytes((raw/entry['path']).read_bytes(),entry)
    train, dev = HiTabSource(raw,'train'), HiTabSource(raw,'validation')
    blocked = [fingerprints(dev.raw_table(tid)) for tid in sorted(dev.table_ids)]
    structures = {f['structure'] for f in blocked};bags = {f['cell_bag'] for f in blocked}
    for sample,record in zip(samples,records):
        require(train.sample(sample['id'])==sample, 'Official training source differs')
        fp=sample['_source_fingerprints']
        require(sample['table_id'][len('hitab:'):] not in dev.table_ids and
                fp['structure'] not in structures and fp['cell_bag'] not in bags, 'Official dev overlap')
        require(official_qa_record(sample,cfg())==record, 'Training prompt/target differs')
    require(samples[:512]==read_jsonl(root/'old512-sources.jsonl') and
            records[:512]==read_jsonl(root/'old512-records.jsonl'), 'Original512 prefix differs')
    tok=AutoTokenizer.from_pretrained(config['model'],local_files_only=True)
    encoded,budget=prepare_training_data(config,records,tok)
    require(budget==load(root/'cpu-training-budget.json'), 'Actual tokenizer training budget differs')
    require(digest([(r['input_ids'],r['labels']) for r in encoded])==p['encoded_inputs_and_labels_hash'],
            'Actual encoded inputs or loss boundaries differ')
    require(len(encoded)==4096 and budget['padding_records']==0 and budget['supervised_tokens_per_epoch']==43889,
            'Frozen exposure differs')
    from tableqa.hitab_pipeline import answer
    from scripts.verify_representation_study import Recorded,stable_equal
    evaluation_samples=read_jsonl(root/'evaluation/samples.jsonl')
    plans=read_jsonl(root/'evaluation/preparations.jsonl');baseline=read_jsonl(root/'evaluation/baseline.jsonl')
    require(len(evaluation_samples)==len(plans)==len(baseline)==100, 'Baseline coverage differs')
    for sample,plan,old in zip(evaluation_samples,plans,baseline):
        require(sample['dataset']=='hitab' and sample['split']=='validation' and
                plan['id']==old['id']==sample['id'], 'Baseline source differs')
        replay=Recorded(old['generation_trace'],tok)
        rebuilt=answer(sample,plan,replay,cfg());replay.finished()
        stable_equal(rebuilt,old,['status','answer','failure','initial_messages','common_preparation_hash'])
    save(root/'server-preflight.json', {'passed':True,'sources_rebuilt':4096,'official_dev_overlap':0,
         'old512_prefix_exact':True,'input_encoding_exact':True,'cached_baseline_qa_replayed':100,'protocol_hash':p['protocol_hash'],
         'expected_steps':512,'expected_supervised_tokens':87778,'new_model_calls':0})


def train_one(root):
    """完整CPU验收后才调用一次训练；不覆盖、不自动恢复已有model目录。"""
    from tableqa.training import train
    p, config, records, _ = inputs(root)
    require(load(root/'server-preflight.json')['protocol_hash']==p['protocol_hash'], 'Missing CPU acceptance')
    require(not (root/'model').exists(), 'Inspect prior training; never restart automatically')
    require(not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),
            'GPU is occupied')
    for name,value in p['base_files'].items():require(sha(Path(config['model'])/name)==value, 'Training base changed')
    result=train(config,records,root/'model')
    save(root/'training-summary.json',result)


def check_exposure(actual, budget, epochs, steps):
    """同时约束总步数、每个来源曝光和监督token，不能靠总数掩盖重复来源。"""
    expected={r['id']:r['target_tokens']*epochs for r in budget['source_exposure']}
    rows=actual['per_source']
    require(len(rows)==len(expected) and len({r['id'] for r in rows})==len(rows), 'Actual source coverage differs')
    require(actual['successful_microbatches']==len(expected)*epochs and actual['optimizer_steps']==steps
            and actual['epoch']==epochs, 'Actual optimization exposure differs')
    require(all(r['record_exposures']==epochs for r in rows), 'Per-source epochs differ')
    require({r['id']:r['target_tokens'] for r in rows}==expected, 'Per-source supervised tokens differ')


def audit(root):
    """审计实际训练、损失和两检查点有限性；只用最终512进行后续QA。"""
    import torch
    from safetensors import safe_open
    p, _, _, _ = inputs(root)
    require(not (root/'training-audit.json').exists(), 'Preserve original training audit')
    folder=root/'model'
    state=load(folder/'checkpoint-512/trainer_state.json')
    require(state['global_step']==512 and state['epoch']==2, 'Training incomplete')
    check_exposure(load(folder/'training_actual_exposure.json'),load(root/'cpu-training-budget.json'),2,512)
    history=load(folder/'training_history.json')
    losses=[r['loss'] for r in history if 'loss' in r]
    require(losses and all(math.isfinite(r[k]) for r in history for k in ['loss','grad_norm'] if k in r),
            'Missing/nonfinite loss or gradient')
    weights={}
    for step in [256,512]:
        path=folder/f'checkpoint-{step}/adapter_model.safetensors';elements=0;nonzero=0
        with safe_open(path,framework='pt',device='cpu') as tensors:
            names=list(tensors.keys())
            for name in names:
                value=tensors.get_tensor(name);elements+=value.numel()
                require(torch.isfinite(value).all().item(), 'Nonfinite adapter tensor')
                if 'lora_B' in name and torch.count_nonzero(value).item():nonzero+=1
        require(nonzero>0, 'Unchanged zero LoRA B')
        weights[str(step)]={'sha256':sha(path),'tensors':len(names),'elements':elements,'nonzero_b':nonzero}
    save(root/'training-audit.json',{'passed':True,'protocol_hash':p['protocol_hash'],'weights':weights,
         'actual_sources':4096,'actual_microbatches':8192,'actual_supervised_tokens':87778,'steps':512,
         'epochs':2,'loss_entries':len(losses),'first_loss':losses[0],'last_loss':losses[-1],
         'checkpoint_selection':'final512 fixed before training','accuracy_measured':False})


def infer(root):
    """仅同100原开发题固定教师计划，加载最终512一次，不生成新教师计划。"""
    from tableqa.hitab_pipeline import answer
    from tableqa.models import make_model
    from scripts.run_component_train_pilot import TokenAuditedModel
    p, _, _, _ = inputs(root)
    audit_record=load(root/'training-audit.json')
    require(audit_record['passed'] and audit_record['protocol_hash']==p['protocol_hash'], 'Training not verified')
    require(not (root/'evaluation/results').exists(), 'Preserve existing evaluation')
    adapter=root/'model/checkpoint-512'
    require(sha(adapter/'adapter_model.safetensors')==audit_record['weights']['512']['sha256'], 'Weights changed')
    for name,value in p['base_files'].items():require(sha(Path(p['qa_model']['model'])/name)==value, 'Inference base changed')
    model_config=dict(p['qa_model'],adapter=str(adapter.resolve()))
    model=TokenAuditedModel(make_model(model_config))
    samples=read_jsonl(root/'evaluation/samples.jsonl');plans=read_jsonl(root/'evaluation/preparations.jsonl')
    require(len(samples)==len(plans)==100, 'Original development100 coverage required')
    for i,(sample,plan) in enumerate(zip(samples,plans)):
        value=answer(sample,plan,model,cfg())
        save(root/'evaluation/results'/f'{i:03d}.json',{'sample_hash':digest(sample),
             'preparation_hash':digest(plan),'prediction':value})
        save(root/'evaluation/progress.json',{'completed':i+1,'n':100})


def verify(root, raw):
    """全量QA逐token重放，再官方判分与按表配对报告；复用教师成本单列。"""
    from transformers import AutoTokenizer
    from tableqa.hitab_pipeline import answer
    from tableqa.hitab_evaluation import OfficialHiTabScorer
    from tableqa.clustered import paired_accuracy
    from tableqa.models import first_object_end
    from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal
    p, _, _, _ = inputs(root)
    samples=read_jsonl(root/'evaluation/samples.jsonl');plans=read_jsonl(root/'evaluation/preparations.jsonl')
    baseline=read_jsonl(root/'evaluation/baseline.jsonl')
    require(len(samples)==len(plans)==len(baseline)==100, 'Evaluation input coverage differs')
    tok=AutoTokenizer.from_pretrained(p['qa_model']['model'],local_files_only=True)
    require({f.name for f in (root/'evaluation/results').glob('*.json')}=={f'{i:03d}.json' for i in range(100)},
            'Exact evaluation coverage required')
    predictions=[]
    for i,(sample,plan,old) in enumerate(zip(samples,plans,baseline)):
        item=load(root/'evaluation/results'/f'{i:03d}.json');pred=item['prediction']
        require(item['sample_hash']==digest(sample) and item['preparation_hash']==digest(plan), 'Binding differs')
        require(old['common_preparation_hash']==digest(plan), 'Baseline used another plan')
        for entry in pred['generation_trace']:
            response=entry['response']
            if response is None:continue
            ids=tok.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)
            text=tok.decode(response['output_token_ids'],skip_special_tokens=True);end=first_object_end(text)
            require(ids==response['input_token_ids'] and len(ids)<=3584, 'Input encoding differs')
            require(0<len(response['output_token_ids'])<=512 and text==response['raw_text'] and
                    response['text']==(text[:end] if end is not None else text), 'Output decoding differs')
        replay=Recorded(pred['generation_trace'],tok);actual=answer(sample,plan,replay,cfg());replay.finished()
        stable_equal(actual,pred,['status','answer','failure','failure_stage','initial_messages','method_hash','common_preparation_hash'])
        trace_equal(actual['generation_trace'],pred['generation_trace']);metric_equal(actual['metrics'],pred['metrics'])
        # 原适配器基线也重建原消息；它没有新增模型调用。
        replay=Recorded(old['generation_trace'],tok);actual=answer(sample,plan,replay,cfg());replay.finished()
        stable_equal(actual,old,['status','answer','failure','initial_messages'])
        predictions.append(pred)
    scorer=OfficialHiTabScorer(raw);scorer.verify_sources()
    a=[scorer.score(v['answer'],s['reference'],status=v['status']) for s,v in zip(samples,baseline)]
    b=[scorer.score(v['answer'],s['reference'],status=v['status']) for s,v in zip(samples,predictions)]
    require(sum(a)==47, 'Original baseline score differs')
    require(sum(len(v['generation_trace']) for v in predictions)<=p['max_evaluation_attempts'], 'Evaluation call budget exceeded')
    report={'paired':paired_accuracy(samples,a,b),'candidate_scores':b,'baseline_scores':a,
            'verified_candidate_qa':100,'verified_cached_baseline_qa':100,'new_teacher_calls':0,
            'new_qa_attempts':sum(len(v['generation_trace']) for v in predictions),
            'candidate_failures':sum(v['status']=='failed' for v in predictions),'teacher_cost_reused':True,
            'new_end_to_end_latency_measured':False,'scope':'original development only; not confirmation/test',
            'training_volume_and_optimizer_exposure_both_changed':True,'default_changed':False}
    write_jsonl(root/'evaluation/predictions.jsonl',predictions)
    save(root/'evaluation/report.json',report)
    save(root/'evaluation/verification.json',{'passed':True,'report_hash':digest(report),'protocol_hash':p['protocol_hash']})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['freeze','train','audit','infer','verify'])
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--raw',type=Path)
    args=parser.parse_args();root=args.root.resolve()
    if args.stage in {'freeze','verify'}:
        require(args.raw is not None, 'Pinned official HiTab source root required')
        globals()[args.stage](root,args.raw.resolve())
    else:globals()[{'train':'train_one'}.get(args.stage,args.stage)](root)
