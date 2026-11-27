"""HiTab S0两检查点独立开发评测，复用100条已验收的教师计划。

本入口单独部署在训练库之外，并绑定自身字节。仅评测原开发题；
主选择固定为chain准确率，direct只是诊断，严格JSON协议不改变。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

from tableqa.accuracy import direct_preparation
from tableqa.clustered import paired_accuracy
from tableqa.data import digest, read_jsonl, write_jsonl
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.hitab_pipeline import answer
from tableqa.models import make_model
from scripts.run_accuracy_study import cfg, source_hash
from scripts.run_hitab_development import binding as original_binding
from scripts.run_hitab_qa_training import inputs as training_inputs, audit as audit_training
from scripts.run_representation_study import filename, load, save
from scripts.verify_representation_study import Recorded, stable_equal, trace_equal, metric_equal


def require(value, message):
    """身份与隔离门槛不受python -O影响。"""
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def choose_checkpoint(chain_accuracies):
    """只接收预登记chain分数；任何direct分数都不参与这个选择函数。"""
    require(set(chain_accuracies)=={32,64},'Both registered checkpoints are required')
    require(all(isinstance(x,(int,float)) and 0<=x<=1 for x in chain_accuracies.values()),
            'Finite primary accuracy in [0,1] required')
    return max(sorted(chain_accuracies),key=chain_accuracies.get)


def freeze(args):
    root=args.root;out=root/'evaluation'
    require(not out.exists(),'Preserve evaluation freeze')
    train,_,_=training_inputs(root)
    registration=load(root/'evaluation-preregistration.json')
    require(registration['training_protocol_hash']==digest(train),'Training preregistration differs')
    require(registration['checkpoint_candidates']==[32,64],'Changed checkpoint candidates')
    require(registration['primary_arm']=='chain: same frozen 32B plans plus trained 3B QA',
            'Primary arm must be chain')
    require(registration['confirmation_used_for_selection'] is False,'Confirmation used for selection')
    base=Path(train['baseline_root']);bp=load(base/'protocol.json')
    samples=read_jsonl(base/'samples.jsonl');preps=[];baseline={'chain':[],'direct':[]}
    require(len(samples)==100 and digest(samples)==bp['samples_hash'],'Changed original development')
    for i,sample in enumerate(samples):
        item=load(base/'plan'/filename(i,sample))
        require(item['binding']==original_binding(bp,sample,'plan'),'Original plan binding differs')
        preps.append(item['value'])
        for arm in baseline:
            item=load(base/arm/filename(i,sample))
            require(item['binding']==original_binding(bp,sample,arm),'Original QA binding differs')
            expected_prep=preps[-1] if arm=='chain' else direct_preparation(sample)
            require(item['value']['common_preparation_hash']==digest(expected_prep),
                    'Original QA used a different preparation')
            baseline[arm].append(item['value'])
    require(load(base/'verification.json')['report_hash']==train['baseline_report_hash'],
            'Baseline report identity differs')
    out.mkdir()
    write_jsonl(out/'samples.jsonl',samples);write_jsonl(out/'preparations.jsonl',preps)
    for arm,rows in baseline.items():write_jsonl(out/('baseline-'+arm+'.jsonl'),rows)
    names=['samples.jsonl','preparations.jsonl','baseline-chain.jsonl','baseline-direct.jsonl']
    save(out/'inputs.json',{'entry_sha256':sha(__file__),'source_hash':source_hash(),
        'training_protocol_hash':digest(train),'registration_hash':digest(registration),
        'baseline_report_hash':train['baseline_report_hash'],'files':{n:sha(out/n) for n in names},
        'expected_checkpoints':[32,64],'arms':['chain','direct'],'primary_arm':'chain',
        'samples_hash':digest(samples),'preparations_hash':digest(preps),
        'teacher_cost_reused':True,'new_end_to_end_latency_measured':False,
        'confirmation_used':False,'test_used':False})


def frozen_inputs(root):
    p=load(root/'evaluation/inputs.json')
    require(p['entry_sha256']==sha(__file__),'Evaluation entry changed')
    require(p['source_hash']==source_hash(),'Frozen training library changed')
    require(p['training_protocol_hash']==digest(load(root/'training-protocol.json')),
            'Training protocol changed')
    require(p['registration_hash']==digest(load(root/'evaluation-preregistration.json')),
            'Selection registration changed')
    for name,value in p['files'].items():
        require(sha(root/'evaluation'/name)==value,'Evaluation inputs changed: '+name)
    return p


def training_ready(root):
    """真实训练队列退出、实际曝光和有限权重验收后，才允许加载检查点。"""
    status=load(root/'training-status.json')
    require(status['phase']=='training_verified','Original training not verified')
    proc=Path('/proc')/str(status['queue_pid'])/'stat'
    if proc.exists():
        ticks=int(proc.read_text().rsplit(')',1)[1].split()[19])
        require(ticks!=status['queue_start_ticks'],'Original training queue is still live')
    audit_training(root)
    require(load(root/'training-audit.json')['passed'] is True,'Training audit failed')


def adapter_identity(root, step):
    require(step in [32,64],'Unregistered checkpoint')
    folder=root/'model'/f'checkpoint-{step}'
    config=load(folder/'adapter_config.json');training_config=load(root/'train-config.json')
    require(config['base_model_name_or_path']==training_config['model'], 'Adapter base model differs')
    require(config['r']==training_config['lora_rank'] and config['lora_alpha']==training_config['lora_alpha'],
            'Adapter configuration differs from frozen training')
    require(sha(folder/'adapter_model.safetensors')==load(root/'training-audit.json')['weights'][str(step)]['sha256'],
            'Audited adapter weights changed')
    return digest({name:sha(folder/name) for name in ['adapter_config.json','adapter_model.safetensors']})


def case_binding(protocol, sample, preparation, step, arm, adapter):
    return digest([protocol,sample,preparation,step,arm,adapter])


def infer(root,step):
    p=frozen_inputs(root);training_ready(root)
    samples=read_jsonl(root/'evaluation/samples.jsonl');preps=read_jsonl(root/'evaluation/preparations.jsonl')
    adapter=adapter_identity(root,step);pending=[]
    for arm in p['arms']:
        for i,(sample,common) in enumerate(zip(samples,preps)):
            prep=common if arm=='chain' else direct_preparation(sample)
            path=root/'evaluation'/f'checkpoint-{step}'/arm/filename(i,sample)
            identity=case_binding(p,sample,prep,step,arm,adapter)
            if path.exists():require(load(path)['binding']==identity,'QA resume identity differs')
            else:pending.append((i,sample,prep,arm,path,identity))
    if not pending:return
    model_cfg=dict(load(root/'training-protocol.json')['qa_model'],
                   adapter=str((root/'model'/f'checkpoint-{step}').resolve()))
    model=make_model(model_cfg)
    warm=model.generate([{'role':'system','content':'Return a JSON object.'},
                         {'role':'user','content':'Return {"ready":true}.'}])
    save(root/'evaluation'/f'warmup-{step}-{time.time_ns()}.json',warm)
    for i,sample,prep,arm,path,identity in pending:
        prediction=answer(sample,prep,model,cfg())
        save(path,{'binding':identity,'adapter_identity':adapter,'prediction':prediction})
        save(root/'evaluation/progress.json',{'checkpoint':step,'arm':arm,'completed':i+1,'n':100})
        print(json.dumps({'checkpoint':step,'arm':arm,'completed':i+1}),flush=True)


def qa_cost(rows):
    """拆开请求尝试、已生成回复与预生成超限；复用教师费用不重复记为新成本。"""
    trace=[item for row in rows for item in row['generation_trace']]
    responses=[item['response'] for item in trace if item['response'] is not None]
    budget=sum((item.get('error') or '').startswith('ContextLimitError:') for item in trace)
    other=len(trace)-len(responses)-budget
    return {'request_attempts':len(trace),'generated_responses':len(responses),
        'pre_generation_budget_rejections':budget,'other_backend_failures':other,
        'generated_input_tokens':sum(r['input_tokens'] for r in responses),
        'generated_output_tokens':sum(r['output_tokens'] for r in responses),
        'complete_generation_token_accounting':other==0,
        'qa_model_seconds':sum(r['metrics']['qa']['model_seconds'] for r in rows)}


def verify(root):
    """400条新QA精确重放后统一评分，失败覆盖不依赖答案是否正确。"""
    from transformers import AutoTokenizer
    p=frozen_inputs(root);training_ready(root)
    samples=read_jsonl(root/'evaluation/samples.jsonl');preps=read_jsonl(root/'evaluation/preparations.jsonl')
    train=load(root/'training-protocol.json');tok=AutoTokenizer.from_pretrained(train['qa_model']['model'],local_files_only=True)
    scorer=OfficialHiTabScorer(Path(train['baseline_root'])/'raw');scorer.verify_sources()
    baseline={};scores={};report={'phase':'development','n':100,'checkpoint_selection_arm':'chain',
        'verified_new_qa':0,'reused_verified_teacher_plans':100,'arms':{},'baseline':{},
        'confirmation_used':False,'test_used':False,'teacher_chain_supervision':False,
        'teacher_cost_reused':True,'new_end_to_end_latency_measured':False}
    for arm in p['arms']:
        baseline[arm]=read_jsonl(root/'evaluation'/('baseline-'+arm+'.jsonl'))
        baseline_scores=[scorer.score(row['answer'],sample['reference'],status=row['status'])
                         for sample,row in zip(samples,baseline[arm])]
        require(len(baseline_scores)==100,'Incomplete baseline')
        original_report=load(Path(train['baseline_root'])/'report.json')
        require(baseline_scores==original_report['arms'][arm]['scores'], 'Original baseline scores differ')
        report['baseline'][arm]={'accuracy':sum(baseline_scores)/100,'predictions_hash':digest(baseline[arm])}
        scores['base-'+arm]=baseline_scores
    for step in p['expected_checkpoints']:
        adapter=adapter_identity(root,step)
        for arm in p['arms']:
            rows=[]
            for i,(sample,common) in enumerate(zip(samples,preps)):
                prep=common if arm=='chain' else direct_preparation(sample)
                item=load(root/'evaluation'/f'checkpoint-{step}'/arm/filename(i,sample))
                require(item['binding']==case_binding(p,sample,prep,step,arm,adapter),'QA binding differs')
                old=item['prediction'];recorded=Recorded(old['generation_trace'],tok)
                new=answer(sample,prep,recorded,cfg());recorded.finished()
                stable_equal(new,old,['answer','status','failure','failure_stage','upstream_failure',
                                     'initial_messages','common_preparation_hash','method_hash'])
                trace_equal(new['generation_trace'],old['generation_trace']);metric_equal(new['metrics'],old['metrics'])
                rows.append(old);report['verified_new_qa']+=1
            key=f'{step}-{arm}';values=[scorer.score(row['answer'],s['reference'],status=row['status'])
                                       for s,row in zip(samples,rows)]
            scores[key]=values
            report['arms'][key]={'accuracy':sum(values)/100,'legal_completed':sum(r['status']=='ok' for r in rows),
                'failures':dict(Counter((r.get('failure') or {}).get('type','ok') for r in rows)),
                'paired_vs_baseline':paired_accuracy(samples,scores['base-'+arm],values,seed=2081),
                'new_qa_cost':qa_cost(rows),'predictions_hash':digest(rows),'adapter_identity':adapter}
            write_jsonl(root/'evaluation'/f'checkpoint-{step}'/(arm+'-predictions.jsonl'),rows)
    selected=choose_checkpoint({step:report['arms'][f'{step}-chain']['accuracy'] for step in p['expected_checkpoints']})
    selection={'checkpoint':selected,'adapter':str((root/'model'/f'checkpoint-{selected}').resolve()),
        'adapter_identity':adapter_identity(root,selected),'primary_arm':'chain',
        'accuracy':report['arms'][f'{selected}-chain']['accuracy'],
        'selection_rule':'original development chain official accuracy; ties earlier checkpoint',
        'registration_hash':p['registration_hash'],'confirmation_used':False,'test_used':False}
    report['selected']=selection;scorer.verify_sources()
    require(report['verified_new_qa']==400,'All four 100-question arms must be covered')
    save(root/'evaluation/report.json',report);save(root/'evaluation/checkpoint-selection.json',selection)
    save(root/'evaluation/verification.json',{'passed':True,'report_hash':digest(report),
        'source_hash':source_hash(),'entry_sha256':sha(__file__),'verified_new_qa':400})
    print(json.dumps({'selected':selection,'accuracies':{k:v['accuracy'] for k,v in report['arms'].items()}}),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['freeze','infer','verify'])
    p.add_argument('--root',type=Path,required=True);p.add_argument('--checkpoint',type=int)
    args=p.parse_args()
    if args.stage=='freeze':freeze(args)
    elif args.stage=='infer':infer(args.root,args.checkpoint)
    else:verify(args.root)


if __name__=='__main__':main()
