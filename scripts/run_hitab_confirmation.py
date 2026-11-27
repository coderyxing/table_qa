"""用户批准的HiTab一次独立确认，仅原v2教师与预选3B S0 checkpoint64。

独立部署在旧4ca训练库之外。100题在任何模型输出前已冻结；两QA共享
同一批教师计划。全量重放后统一判分，不使用确认结果选权重、改提示或重抽题。
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time

from tableqa.clustered import paired_accuracy
from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.hitab import HiTabSource,fingerprints
from tableqa.hitab_evaluation import OfficialHiTabScorer
from tableqa.hitab_pipeline import prepare,answer,identity
from tableqa.models import ReplayModel,make_model
from scripts.download_hitab import verify_bytes
from scripts.run_accuracy_study import cfg,source_hash
from scripts.run_representation_study import load,save,filename
from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal

SOURCE='4ca7d61d44f5c5e642717c42fb63ad8e4ba6216520612bd1b3b3ce905681f4b4'
WEIGHTS='16dc192d08c1e7827d1e4edcad005e43a840882e94b3206f661e9049998bb50a'
ADAPTER='0a395262c77c006d041d4b3b426893f838efbc97f0ed71ede7486755fd6168d4'
QUESTION_FREEZE='1445ca2bdb2084c4aa4ea089f4699642be40bff01f7688d1ec9e99366d8c79aa'
SAMPLES='af9dc167e3fe733b2d1c70dee58ac8e26b13c04b0c3d40637edd732f50811434'


def require(value,message):
    if not value:raise ValueError(message)


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):h.update(block)
    return h.hexdigest()


def adapter_identity(path):
    return digest({n:sha(Path(path)/n) for n in ['adapter_config.json','adapter_model.safetensors']})


def isolation(samples,development,train_fps,train_ids):
    """原表ID、结构和保守内容指纹均隔离，重复题／重复内容不能充数。"""
    ids=[s['id'] for s in samples];tables=[s['table_id'] for s in samples]
    require(len(set(ids))==len(ids),'Duplicate confirmation question')
    require(len(set(tables))==len(tables),'Duplicate confirmation table')
    require(not set(ids)&{s['id'] for s in development},'Development question overlap')
    require(not set(tables)&{s['table_id'] for s in development},'Development table overlap')
    for kind in ['structure','cell_bag']:
        current=[s['_source_fingerprints'][kind] for s in samples]
        require(len(set(current))==len(current),'Duplicate confirmation content')
        require(not set(current)&{s['_source_fingerprints'][kind] for s in development},'Development content overlap')
        require(not set(current)&{fp[kind] for fp in train_fps},'Official train content overlap')
    require(not set(tables)&{'hitab:'+tid for tid in train_ids},'Official train ID overlap')
    return {'questions':len(samples),'tables':len(tables),'train_and_development_overlap':0}


def reverify_model(config,previous):
    """正式确认前重新读取全部基座权重和配置字节，匹配此前官方快照审计。"""
    folder=Path(config['model']).resolve();files={}
    for name,value in previous['files'].items():
        path=(folder/name).resolve();require(path.is_relative_to(folder),'Model file escaped model directory')
        require(path.stat().st_size==value['size'] and sha(path)==value['sha256'],'Base model bytes changed: '+name)
        files[name]={'sha256':value['sha256'],'size':path.stat().st_size,'mtime_ns':path.stat().st_mtime_ns}
    return {'revision':previous['revision'],'files':files}


def freeze(args):
    from transformers import AutoTokenizer
    root=args.root;sft=args.sft
    require(not (root/'protocol.json').exists(),'Never overwrite independent confirmation freeze')
    require(source_hash()==SOURCE,'Use the original unchanged 4ca library, not a compression candidate')
    archive=load(sft/'archive-manifest.json')
    names=['training-protocol.json','train-config.json','training-audit.json','model/training_actual_exposure.json','download-manifest.json',
           'evaluation/report.json','evaluation/verification.json','evaluation/checkpoint-selection.json']
    for name in names:require(sha(sft/name)==archive[name],'Verified S0 artifact changed: '+name)
    report=load(sft/'evaluation/report.json');selection=load(sft/'evaluation/checkpoint-selection.json')
    require(load(sft/'evaluation/verification.json')['report_hash']==digest(report),'S0 report not verified')
    require(selection==report['selected'] and selection['checkpoint']==64 and selection['accuracy']==.47,
            'Changed preselected checkpoint')
    require(load(sft/'evaluation/queue-status.json')['phase']=='development_verified','S0 evaluation not complete')
    actual=load(sft/'model/training_actual_exposure.json')
    require(actual['successful_microbatches']==1024 and len(actual['per_source'])==512
        and all(r['record_exposures']==2 for r in actual['per_source'])
        and sum(r['target_tokens'] for r in actual['per_source'])==11022,'Actual training exposure differs')
    require(sha(Path(selection['adapter'])/'adapter_model.safetensors')==WEIGHTS,'Selected checkpoint bytes changed')
    require(adapter_identity(selection['adapter'])==ADAPTER==selection['adapter_identity'],'Adapter/config identity differs')
    train=load(sft/'training-protocol.json');original_root=Path(train['baseline_root']);old=load(original_root/'protocol.json')
    require(digest(identity(cfg()))==digest(old['method']),'Original v2 inference protocol changed')
    samples=read_jsonl(root/'samples.jsonl');questions=load(root/'question-freeze.json')
    require(sha(root/'question-freeze.json')==QUESTION_FREEZE and sha(root/'samples.jsonl')==SAMPLES,
            'Inputs differ from the original sealed CPU preparation archive')
    dev=read_jsonl(sft/'evaluation/samples.jsonl')
    require(len(samples)==100 and digest(samples)==questions['samples_hashes']['confirmation'],'Frozen confirmation questions changed')
    require(digest(dev)==questions['samples_hashes']['development'],'Development selection changed')
    require(all(s['dataset']=='hitab' and s['split']=='validation' for s in samples),'Official HiTab dev confirmation only')
    for entry in load(sft/'download-manifest.json')['files']:verify_bytes((sft/'raw'/entry['path']).read_bytes(),entry)
    official_train=HiTabSource(sft/'raw','train');official_dev=HiTabSource(sft/'raw','validation')
    fps=[fingerprints(official_train.raw_table(tid)) for tid in sorted(official_train.table_ids)]
    for s in samples:require(official_dev.sample(s['id'])==s,'Confirmation source does not reconstruct from official dev')
    isolated=isolation(samples,dev,fps,official_train.table_ids)
    teacher=old['models']['teacher'];baseline=dict(old['models']['qa'],adapter=None)
    candidate=dict(baseline,adapter=selection['adapter'])
    teacher_identity=reverify_model(teacher,old['model_identity']['teacher'])
    print('Official teacher model bytes reverified',flush=True)
    qa_identity=reverify_model(baseline,old['model_identity']['qa'])
    print('Official QA base model bytes reverified',flush=True)
    tokenizer=AutoTokenizer.from_pretrained(teacher['model'],local_files_only=True)
    prompts=[];lengths=[]
    for s in samples:
        # 仅通过Replay捕获消息，不保存虚构轨迹或将其用作训练来源。
        value=prepare(s,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg())
        messages=value['generation_trace'][0]['messages']
        prompts.append({'id':s['id'],'messages':messages})
        lengths.append(len(tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)))
    scorer=OfficialHiTabScorer(original_root/'raw');scorer.verify_sources()
    write_jsonl(root/'initial-prompts.jsonl',prompts)
    save(root/'isolation.json',isolated)
    save(root/'protocol.json',{'phase':'independent_confirmation','source_hash':source_hash(),
        'entry_sha256':sha(__file__),'samples_hash':digest(samples),'question_freeze_hash':digest(questions),
        'development_report_hash':digest(report),'selection_hash':digest(selection),'sft_root':str(sft.resolve()),
        'models':{'teacher':teacher,'baseline':baseline,'candidate':candidate},
        'teacher_identity':teacher_identity,'qa_base_identity':qa_identity,'adapter_identity':ADAPTER,
        'method':identity(cfg()),'n':100,'scorer':scorer.protocol(),'initial_prompts_hash':digest(prompts),
        'initial_over_3584':sum(n>3584 for n in lengths),'initial_max':max(lengths),
        'checkpoint_selection':'already fixed checkpoint64 on development; no reselection',
        'training':False,'compressed_candidate':False,'test_used':False,'all_failures_retained':True})


def inputs(root):
    p=load(root/'protocol.json');samples=read_jsonl(root/'samples.jsonl')
    require(p['source_hash']==source_hash()==SOURCE and p['entry_sha256']==sha(__file__),'Frozen confirmation runtime changed')
    require(p['samples_hash']==digest(samples) and p['question_freeze_hash']==digest(load(root/'question-freeze.json')),
            'Frozen confirmation inputs changed')
    require(p['initial_prompts_hash']==digest(read_jsonl(root/'initial-prompts.jsonl')),'Frozen prompt export changed')
    require(adapter_identity(p['models']['candidate']['adapter'])==p['adapter_identity'],'Frozen candidate weights changed')
    for role,key in [('teacher','teacher_identity'),('baseline','qa_base_identity')]:
        for name,value in p[key]['files'].items():
            stat=(Path(p['models'][role]['model'])/name).stat()
            require(stat.st_size==value['size'] and stat.st_mtime_ns==value['mtime_ns'],'Frozen base model changed')
    return p,samples


def binding(p,s,stage):
    return digest([p,s,stage])


def infer(root,stage):
    p,samples=inputs(root);pending=[]
    for i,s in enumerate(samples):
        path=root/stage/filename(i,s);key=binding(p,s,stage)
        if path.exists():require(load(path)['binding']==key,'Confirmation resume identity differs')
        else:pending.append((i,s,path,key))
    if not pending:return
    model=make_model(p['models']['teacher' if stage=='plan' else stage])
    warm=model.generate([{'role':'system','content':'Return a JSON object.'},{'role':'user','content':'Return {"ready":true}.'}])
    save(root/f'warmup-{stage}-{time.time_ns()}.json',warm)
    exported={r['id']:r['messages'] for r in read_jsonl(root/'initial-prompts.jsonl')}
    for i,s,path,key in pending:
        if stage=='plan':
            value=prepare(s,model,cfg())
            require(value['generation_trace'][0]['messages']==exported[s['id']],'Actual first prompt differs from freeze')
        else:
            item=load(root/'plan'/filename(i,s));require(item['binding']==binding(p,s,'plan'),'Common plan identity differs')
            value=answer(s,item['value'],model,cfg())
        save(path,{'binding':key,'value':value})
        save(root/'progress.json',{'stage':stage,'completed':i+1,'n':len(samples)})
        print({'stage':stage,'completed':i+1},flush=True)


def verify(root):
    from transformers import AutoTokenizer
    p,samples=inputs(root);tokenizers={role:AutoTokenizer.from_pretrained(p['models'][role]['model'],local_files_only=True)
                                      for role in ['teacher','baseline']}
    predictions={'baseline':[],'candidate':[]};plans=[]
    for i,s in enumerate(samples):
        item=load(root/'plan'/filename(i,s));require(item['binding']==binding(p,s,'plan'),'Plan binding differs')
        old=item['value'];recorded=Recorded(old['generation_trace'],tokenizers['teacher'])
        new=prepare(s,recorded,cfg());recorded.finished()
        stable_equal(new,old,['status','operations','operation_chain','failure','errors','trace','evidence','method_hash'])
        trace_equal(new['generation_trace'],old['generation_trace']);metric_equal(new['metrics'],old['metrics']);plans.append(old)
        for arm in predictions:
            item=load(root/arm/filename(i,s));require(item['binding']==binding(p,s,arm),'QA binding differs')
            pred=item['value'];recorded=Recorded(pred['generation_trace'],tokenizers['baseline'])
            new=answer(s,old,recorded,cfg());recorded.finished()
            stable_equal(new,pred,['answer','status','failure','failure_stage','upstream_failure','initial_messages','common_preparation_hash','method_hash'])
            trace_equal(new['generation_trace'],pred['generation_trace']);metric_equal(new['metrics'],pred['metrics'])
            predictions[arm].append(pred)
    original=Path(load(Path(p['sft_root'])/'training-protocol.json')['baseline_root'])
    scorer=OfficialHiTabScorer(original/'raw');scorer.verify_sources()
    scores={arm:[scorer.score(row['answer'],s['reference'],status=row['status']) for s,row in zip(samples,rows)]
            for arm,rows in predictions.items()}
    report={'phase':'independent_confirmation','n':100,'verified_plans':100,'verified_qa':200,
        'method_hash':digest(p['method']),'checkpoint':64,'training':False,'test_used':False,
        'plan_statuses':dict(Counter(r['status'] for r in plans)),
        'plan_failures':dict(Counter((r.get('failure') or {}).get('type','ok') for r in plans)),
        'arms':{},'paired':paired_accuracy(samples,scores['baseline'],scores['candidate'],seed=2083),
        'scope':'one fixed independent confirmation; do not tune on these results'}
    for arm,rows in predictions.items():
        report['arms'][arm]={'accuracy':sum(scores[arm])/100,'legal_completed':sum(r['status']=='ok' for r in rows),
            'failures':dict(Counter((r.get('failure') or {}).get('type','ok') for r in rows)),
            'predictions_hash':digest(rows),'scores':scores[arm]}
        write_jsonl(root/arm/'predictions.jsonl',rows)
    scorer.verify_sources();save(root/'report.json',report)
    save(root/'verification.json',{'passed':True,'source_hash':source_hash(),'entry_sha256':sha(__file__),'report_hash':digest(report)})
    print({arm:r['accuracy'] for arm,r in report['arms'].items()},flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['freeze','plan','baseline','candidate','verify'])
    p.add_argument('--root',type=Path,required=True);p.add_argument('--sft',type=Path)
    args=p.parse_args()
    if args.stage=='freeze':freeze(args)
    elif args.stage=='verify':verify(args.root)
    else:infer(args.root,args.stage)


if __name__=='__main__':main()
