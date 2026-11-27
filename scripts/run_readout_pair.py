"""QA读出配对试训闭环：两个48步适配器、固定R2开发和未用合成探针。

不调用教师，不选择中间检查点，不改默认模型。所有阶段使用独立冻结
源码/数据；记录真实重复来源曝光，禁止把控制组的重复记录当新来源。
"""
import argparse
import gc
import json
import math
from pathlib import Path
import subprocess
import sys

from tableqa.data import digest,read_jsonl,write_jsonl
from scripts.run_fixed_context_qa import load,save,sha,require
from scripts.run_accuracy_study import cfg

ARMS=('official_replay','synthetic_readout')


def inputs(root):
    p=load(root/'protocol.json');body=dict(p);h=body.pop('protocol_hash')
    require(digest(body)==h,'Protocol differs')
    source=Path(__file__).resolve().parents[1];manifest=load(root/'source/source-manifest.json')
    require(digest(manifest)==p['source_manifest_hash'],'Source manifest differs')
    for n,v in manifest.items():require(sha(source/n)==v,'Executed source differs: '+n)
    for n,v in p['files'].items():require(sha(root/n)==v,'Frozen input differs: '+n)
    require(p['arms']==list(ARMS) and p['steps']==48 and p['epochs']==1 and p['max_new_qa_attempts']==622,
            'Registered scope differs')
    return p


def model_identity(p):
    for n,h in p['base_files'].items():require(sha(Path(p['qa_model']['model'])/n)==h,'Base model changed')
    require(digest({n:sha(Path(p['qa_model']['adapter'])/n) for n in ['adapter_config.json','adapter_model.safetensors']})
            ==p['original_adapter_hash'],'Original adapter changed')


def preflight(root):
    """服务器只用CPU重建全部训练编码、监督边界、来源与基线QA。"""
    from transformers import AutoTokenizer
    from tableqa.training import prepare_training_data
    from tableqa.readout_audit import audit as visible_audit
    from tableqa.accuracy_repair import official_qa_record,answer
    from scripts.verify_representation_study import Recorded,stable_equal
    p=inputs(root);model_identity(p);require(not (root/'server-preflight.json').exists(),'Preserve prior acceptance')
    tok=AutoTokenizer.from_pretrained(p['qa_model']['model'],local_files_only=True)
    official=read_jsonl(root/'official-records.jsonl');sources=read_jsonl(root/'official-sources.jsonl')
    require(len(official)==len(sources)==512,'Original512 coverage differs')
    for s,r in zip(sources,official):
        rebuilt=official_qa_record(s,cfg())
        require(s['split']=='train' and rebuilt['messages']==r['messages'] and rebuilt['target']==r['target'],
                'Official source/prompt/target changed')
    synthetic=read_jsonl(root/'synthetic-records.jsonl');audit=read_jsonl(root/'synthetic-audit.jsonl')
    require(len(synthetic)==len(audit)==256,'Synthetic256 coverage differs')
    from tableqa.readout_curriculum import build
    require(synthetic==build(256)[0],'Synthetic generator does not reproduce frozen records')
    for r,a in zip(synthetic,audit):
        require(r['source_sample_hash']==digest(a['source']),'Synthetic source differs')
        visible_audit(r,a['family'])
    same=lambda x,y:(x['id'],x['messages'],x['target'])==(y['id'],y['messages'],y['target'])
    for arm in ARMS:
        records=read_jsonl(root/arm/'records.jsonl');config=load(root/arm/'train-config.json')
        require(len(records)==768 and all(same(x,y) for x,y in zip(records[:512],official)), 'Shared official prefix differs')
        expected=[official[i] for i in p['official_replay_indices']] if arm==ARMS[0] else synthetic
        require(all(same(x,y) for x,y in zip(records[512:],expected)),'Extra supervision differs')
        require(config['max_epochs']==1 and config['seed']==42 and config['micro_batch']==1 and
                config['gradient_accumulation_steps']==16 and 'initial_adapter' not in config and
                config['model']==p['qa_model']['model'] and config['lora_rank']==32 and config['lora_alpha']==64 and
                config['learning_rate']==1e-4,'Training settings differ')
        require(all(r['split']=='train' and r['kind']=='answer' and r['stage']=='qa' and
                    r['teacher_chain_supervision'] is False for r in records),'Non-QA/heldout supervision mixed into train')
        encoded,budget=prepare_training_data(config,records,tok)
        require(budget==load(root/arm/'cpu-budget.json') and len(encoded)==768 and
                budget['supervised_tokens_per_epoch']==7134,'Actual training budget differs')
        require(digest([(v['input_ids'],v['labels']) for v in encoded])==p['encoding_hashes'][arm], 'Input/loss-boundary encoding differs')
    probe=read_jsonl(root/'probe-records.jsonl');proof=read_jsonl(root/'probe-audit.jsonl')
    require(len(probe)==len(proof)==96 and all(r['split']=='validation' and r['probe_only'] for r in probe),'Heldout probe differs')
    require(not {digest(r['messages']) for r in probe}&{digest(r['messages']) for r in official+synthetic},'Probe visible input overlap')
    for r,a in zip(probe,proof):
        require(r['source_sample_hash']==digest(a['source']),'Probe source differs')
        visible_audit(r,a['family'])
    samples=read_jsonl(root/'evaluation/samples.jsonl');plans=read_jsonl(root/'evaluation/preparations.jsonl')
    baseline=read_jsonl(root/'evaluation/baseline.jsonl')
    require(len(samples)==len(plans)==len(baseline)==100,'Original development100 differs')
    from tableqa.data import table_fingerprint
    train_tables={table_fingerprint(s['table']) for s in sources} | {table_fingerprint(a['source']['table']) for a in audit}
    require(not train_tables & {table_fingerprint(s['table']) for s in samples},'Training/development table overlap')
    require(not train_tables & {table_fingerprint(a['source']['table']) for a in proof},'Probe source table overlap')
    for s,plan,q in zip(samples,plans,baseline):
        require(s['dataset']=='wikitq' and s['split']=='validation' and plan['id']==q['id']==s['id'], 'Evaluation source differs')
        replay=Recorded(q['generation_trace'],tok);rebuilt=answer(s,plan,replay,cfg(),'R2');replay.finished()
        stable_equal(rebuilt,q,['status','answer','failure','initial_messages','common_preparation_hash'])
    save(root/'server-preflight.json',{'passed':True,'protocol_hash':p['protocol_hash'],'training_records_encoded':1536,
         'synthetic_visible_audited':256,'cached_development_replayed':100,'new_model_calls':0})


def train_one(root,arm):
    from tableqa.training import train
    require(arm in ARMS,'Unknown arm');p=inputs(root);model_identity(p)
    acceptance=load(root/'server-preflight.json')
    require(acceptance['passed'] is True and acceptance['protocol_hash']==p['protocol_hash'],'CPU acceptance missing')
    approval=load(root/'authorization.json')
    require(approval['approved'] is True and approval['protocol_hash']==p['protocol_hash'],'Scope not registered')
    require(not (root/arm/'model').exists(),'Never restart/overwrite an adapter')
    require(not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),'GPU occupied')
    result=train(load(root/arm/'train-config.json'),read_jsonl(root/arm/'records.jsonl'),root/arm/'model')
    save(root/arm/'training-summary.json',result)


def exposure(actual,budget):
    require(actual['successful_microbatches']==768 and actual['optimizer_steps']==48 and actual['epoch']==1,
            'Actual optimizer exposure differs')
    key=lambda r:(r['dataset'],r['id'])
    rows=actual['per_source'];expected=budget['source_exposure']
    require(sum(r['record_exposures'] for r in rows)==768 and sum(r['target_tokens'] for r in rows)==7134,
            'Actual aggregate record/token exposure differs')
    require(len(rows)==len({key(r) for r in rows})==len(expected),'Actual distinct source coverage differs')
    require({key(r):(r['record_exposures'],r['target_tokens']) for r in rows}==
            {key(r):(r['record_exposures'],r['target_tokens']) for r in expected},'Actual per-source exposure differs')


def audit_training(root,arm):
    import torch
    from safetensors import safe_open
    require(arm in ARMS,'Unknown arm');p=inputs(root);folder=root/arm/'model'
    require(not (root/arm/'training-audit.json').exists(),'Preserve prior weight audit')
    state=load(folder/'checkpoint-48/trainer_state.json');require(state['global_step']==48 and state['epoch']==1,'Training incomplete')
    exposure(load(folder/'training_actual_exposure.json'),load(root/arm/'cpu-budget.json'))
    history=load(folder/'training_history.json');losses=[v['loss'] for v in history if 'loss'in v]
    require(losses and all(math.isfinite(v[k]) for v in history for k in ['loss','grad_norm'] if k in v),'Nonfinite/missing loss history')
    path=folder/'checkpoint-48/adapter_model.safetensors';elements=0;nonzero=0
    with safe_open(path,framework='pt',device='cpu') as tensors:
        names=list(tensors.keys())
        for name in names:
            value=tensors.get_tensor(name);elements+=value.numel();require(torch.isfinite(value).all().item(),'Nonfinite weights')
            if 'lora_B'in name and torch.count_nonzero(value).item():nonzero+=1
    require(len(names)==504 and elements==59867136 and nonzero==252,'Unexpected/untrained adapter tensors')
    adapter_config=load(folder/'checkpoint-48/adapter_config.json')
    require(adapter_config['base_model_name_or_path']==p['qa_model']['model'] and
            adapter_config['r']==32 and adapter_config['lora_alpha']==64,'Actual adapter configuration differs')
    save(root/arm/'training-audit.json',{'passed':True,'protocol_hash':p['protocol_hash'],'sha256':sha(path),
         'adapter_identity':digest({n:sha(folder/'checkpoint-48'/n) for n in ['adapter_config.json','adapter_model.safetensors']}),
         'tensors':len(names),'elements':elements,'nonzero_b':nonzero,'steps':48,'epoch':1,'first_loss':losses[0],
         'last_loss':losses[-1],'actual_sources':len(load(folder/'training_actual_exposure.json')['per_source'])})


def probe_one(record,model):
    """探针单次作答，无修复；仅评测规范答案读出，不冒充官方准确率。"""
    from tableqa.row_abstracts import CallLedger,_validated_call,validate_answer
    from tableqa.representation import finish_metrics
    from time import perf_counter
    started=perf_counter()
    ledger=CallLedger(model);answer=None;failure=None
    try:answer=_validated_call(ledger,record['messages'],'qa',lambda v:validate_answer(v,'short'),0)
    except (ValueError,KeyError,TypeError,RuntimeError,OSError,StopIteration) as exc:
        failure={'type':type(exc).__name__,'message':str(exc)}
    return {'status':'failed' if failure else 'ok','answer':answer,'failure':failure,
            'generation_trace':ledger.trace,'metrics':finish_metrics(ledger,started)}


def infer(root):
    from tableqa.models import make_model
    from tableqa.accuracy_repair import answer
    from scripts.run_component_train_pilot import TokenAuditedModel
    p=inputs(root);model_identity(p);require(not (root/'evaluation/results').exists(),'Preserve existing evaluation')
    for arm in ARMS:require(load(root/arm/'training-audit.json')['passed'],'Training audit missing')
    probe=read_jsonl(root/'probe-records.jsonl');samples=read_jsonl(root/'evaluation/samples.jsonl');plans=read_jsonl(root/'evaluation/preparations.jsonl')
    (root/'evaluation/results').mkdir()
    for arm in ('original',)+ARMS:
        config=dict(p['qa_model'])
        if arm!='original':
            adapter=root/arm/'model/checkpoint-48'
            require(sha(adapter/'adapter_model.safetensors')==load(root/arm/'training-audit.json')['sha256'],'Weights changed')
            require(digest({n:sha(adapter/n) for n in ['adapter_config.json','adapter_model.safetensors']})==
                    load(root/arm/'training-audit.json')['adapter_identity'],'Adapter configuration changed')
            config['adapter']=str(adapter.resolve())
        model=TokenAuditedModel(make_model(config))
        for i,record in enumerate(probe):
            save(root/'evaluation/results'/arm/'probe'/f'{i:03d}.json',probe_one(record,model))
        if arm!='original':
            for i,(s,plan) in enumerate(zip(samples,plans)):
                value=answer(s,plan,model,cfg(),'R2')
                save(root/'evaluation/results'/arm/'development'/f'{i:03d}.json',value)
                save(root/'evaluation/progress.json',{'arm':arm,'phase':'development','completed':i+1,'n':100})
        del model;gc.collect()
        import torch
        torch.cuda.empty_cache()


def verify(root,official):
    from transformers import AutoTokenizer
    from tableqa.models import first_object_end
    from tableqa.accuracy_repair import answer
    from tableqa.clustered import paired_accuracy
    from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal
    p=inputs(root);tok=AutoTokenizer.from_pretrained(p['qa_model']['model'],local_files_only=True)
    for n in ['tokenizer.json','tokenizer_config.json','vocab.json','merges.txt']:
        require(sha(Path(p['qa_model']['model'])/n)==p['base_files'][n],'Tokenizer changed')
    samples=read_jsonl(root/'evaluation/samples.jsonl');plans=read_jsonl(root/'evaluation/preparations.jsonl')
    baseline=read_jsonl(root/'evaluation/baseline.jsonl');probe=read_jsonl(root/'probe-records.jsonl')
    calls=0;probe_scores={};predictions={'original':baseline}
    for arm in ('original',)+ARMS:
        folder=root/'evaluation/results'/arm/'probe';require({f.name for f in folder.glob('*.json')}=={f'{i:03d}.json' for i in range(96)},'Probe coverage differs')
        jobs=[('probe',i,r,load(folder/f'{i:03d}.json')) for i,r in enumerate(probe)]
        if arm!='original':
            folder=root/'evaluation/results'/arm/'development';require({f.name for f in folder.glob('*.json')}=={f'{i:03d}.json' for i in range(100)},'Development coverage differs')
            predictions[arm]=[load(folder/f'{i:03d}.json') for i in range(100)]
            jobs += [('development',i,s,q) for i,(s,q) in enumerate(zip(samples,predictions[arm]))]
        scores=[]
        for kind,i,s,q in jobs:
            calls+=len(q['generation_trace'])
            require(len(q['generation_trace'])<=(1 if kind=='probe' else 2-plans[i]['metrics']['repairs']), 'Shared call limit differs')
            for entry in q['generation_trace']:
                response=entry['response']
                if response is None:continue
                ids=tok.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)
                output=response['output_token_ids'];raw=tok.decode(output,skip_special_tokens=True);end=first_object_end(raw)
                require(ids==response['input_token_ids'] and len(ids)<=3584 and 0<len(output)<=512,'Token encoding differs')
                require(len(output)==response['output_tokens'] and response['raw_text']==raw and
                        response['text']==(raw[:end] if end is not None else raw),'Output decoding differs')
            replay=Recorded(q['generation_trace'],tok)
            actual=probe_one(s,replay) if kind=='probe' else answer(s,plans[i],replay,cfg(),'R2');replay.finished()
            stable_equal(actual,q,['status','answer','failure']);trace_equal(actual['generation_trace'],q['generation_trace'])
            if kind=='development':
                stable_equal(actual,q,['initial_messages','common_preparation_hash','method_hash']);metric_equal(actual['metrics'],q['metrics'])
            else:scores.append(int(q['status']=='ok' and [str(v) for v in q['answer']]==json.loads(s['target'])['answer']))
        probe_scores[arm]={'strict_canonical_readout_accuracy':sum(scores)/96,'scores':scores,'n':96}
    require(calls<=622,'Total generation limit exceeded')
    output=root/'evaluation/statistics';require(not output.exists(),'Preserve previous statistics');output.mkdir()
    all_scores={}
    for arm,rows in predictions.items():
        folder=output/arm;folder.mkdir();write_jsonl(folder/'samples.jsonl',samples);write_jsonl(folder/'predictions.jsonl',rows)
        cmd=[sys.executable,'-X','utf8','-B','-m','scripts.evaluate_wtq_official',str(folder/'samples.jsonl'),str(folder/'predictions.jsonl'),str(folder/'official'),'--evaluator',str(official/'evaluator.py'),'--tagged',str(official/'tagged/data')]
        result=subprocess.run(cmd,cwd=Path(__file__).resolve().parents[1],text=True,encoding='utf-8',capture_output=True)
        (folder/'official.log').write_text(result.stdout+result.stderr,encoding='utf-8');require(result.returncode==0,'Official scoring failed')
        scored=load(folder/'official/scores.json')['scores'];require([v['id'] for v in scored]==[s['id'] for s in samples],'Score alignment differs')
        all_scores[arm]=[v['score'] for v in scored]
    require(sum(all_scores['original'])==57,'Retained baseline differs')
    report={'development':{arm:paired_accuracy(samples,all_scores['original'],all_scores[arm]) for arm in ARMS},
        'candidate_vs_replay':paired_accuracy(samples,all_scores[ARMS[0]],all_scores[ARMS[1]]),
        'probe':probe_scores,'new_qa_attempts':calls,'new_teacher_calls':0,'scope':'original development plus synthetic mechanism probe; no confirmation/test',
        'default_changed':False,'protocol_hash':p['protocol_hash'],'checkpoint_selection':'final48 only',
        'input_compute_and_per_source_exposure_matched':False}
    save(root/'evaluation/report.json',report);save(root/'evaluation/verification.json',{'passed':True,'report_hash':digest(report),'protocol_hash':p['protocol_hash']})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['preflight','train','audit','infer','verify'])
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--arm',choices=ARMS);parser.add_argument('--official',type=Path)
    a=parser.parse_args();root=a.root.resolve()
    if a.stage=='preflight':preflight(root)
    elif a.stage=='train':train_one(root,a.arm)
    elif a.stage=='audit':audit_training(root,a.arm)
    elif a.stage=='infer':infer(root)
    else:
        require(a.official is not None,'Pinned official evaluator required');verify(root,a.official.resolve())
