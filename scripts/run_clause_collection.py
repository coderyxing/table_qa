"""新采集候选的独立冻结/CPU预检/单卡分阶段运行；不会自动启动训练。

教师为原32B BF16，显式单GPU+CPU卸载；教师阶段退出后另起QA阶段加载原3B。
支持在同一冻结100题中先执行前1/20题，再续到100，不重生成已有绑定记录。
"""
import argparse
from copy import deepcopy
import csv
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile

from tableqa.clause_collection import METHOD,request,parse,planning_messages,collect,complete,replay
from tableqa.data import digest,example,write_jsonl
from tableqa.domain_supervision import require
from scripts.run_accuracy_study import cfg
from scripts.run_domain_supervision import source_manifest
from scripts.prepare_role_train_sources import identity as table_identity,select_ids


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):h.update(block)
    return h.hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8'))
def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(value,indent=2,ensure_ascii=False),encoding='utf-8');temp.replace(path)


def verify_official(samples,selection,registry,archive):
    """重建选题前的完整train身份/排除和固定hash，不按题面/分数重选。"""
    require(sha(archive)==selection['official_archive_sha256'],'Official archive changed')
    with zipfile.ZipFile(archive) as bundle:
        source=bundle.read('tabfact/tokenized_data/train_examples.json')
        require(hashlib.sha256(source).hexdigest()==selection['official_train_json_sha256'],'Official statements changed')
        official=json.loads(source);tables={};identities={}
        for tid in official:
            matrix=list(csv.reader(io.StringIO(bundle.read('tabfact/data/all_csv/'+tid).decode('utf-8'),newline=''),delimiter='#'))
            table={'headers':matrix[0],'rows':matrix[1:]};identities[tid]=table_identity(tid,table)
            if any(s['table_id']==tid for s in samples):tables[tid]=table
        chosen,_=select_ids({tid:len(v[0]) for tid,v in official.items()},identities,registry,count=100,seed=selection['selection']['seed'])
        require(chosen==[s['id'] for s in samples],'Independent fixed-hash selection differs')
        for sample in samples:
            tid,index=sample['id'].rsplit(':',1);index=int(index);questions,labels,caption=official[tid];table=tables[tid]
            expected=example('tabfact','train',sample['id'],tid,table['headers'],table['rows'],questions[index],int(labels[index]),title=caption)
            require(sample==expected,'Official source rebuild differs')


def freeze(args):
    require(not args.root.exists(),'Existing study directory')
    samples=load(args.sources/'samples.json');selection=load(args.sources/'report.json');registry=load(args.sources/'blocked-identities.json')
    require(len(samples)==100 and digest(samples)==selection['samples_hash'],'Fixed100 source identity differs')
    require(selection['selection']['selection_uses_labels_question_length_or_scores'] is False,'Identity-only selection required')
    verify_official(samples,selection,registry,args.archive)
    parent=load(args.model_proof)
    require(parent['teacher']['model'].endswith('Qwen2.5-32B-Instruct-5ede1c97') and
            parent['qa']['model'].endswith('Qwen2.5-3B-Instruct-aa8e7253'),'Original base models required')
    teacher=deepcopy(parent['teacher'])
    teacher['device_map']={'model.embed_tokens':0,'model.norm':0,'lm_head':0,
        **{f'model.layers.{i}':0 if i<31 else 'cpu' for i in range(64)}}
    for model in [teacher,parent['qa']]:
        require(model['max_input_tokens']==3584 and model['max_new_tokens']==512,'Frozen3584/512 budgets required')
    args.root.mkdir(parents=True)
    for name,value in [('samples',samples),('selection',selection),('blocked-identities',registry)]:save(args.root/(name+'.json'),value)
    # 只复制已认证官方train ZIP，不下载或更换任何模型。
    import shutil
    shutil.copy2(args.archive,args.root/'official-train.zip')
    p={'method':METHOD,'samples_hash':digest(samples),'attempted_sources':100,'total_call_cap':400,
       'models':{'teacher':teacher,'qa':parent['qa']},'model_files':parent['model_files'],
       'qa_adapter_hash':parent['qa_adapter_hash'],'teacher_placement':'31 layers GPU0 +33 CPU, original BF16',
       'inputs':{name:sha(args.root/name) for name in ['samples.json','selection.json','blocked-identities.json','official-train.zip']},
       'source_manifest':source_manifest(),'training_started':False,'formal_test':False,'default_changed':False,
       'limits':'Known historical registry only; full official dev/test content census not newly proven; no semantic approval'}
    save(args.root/'protocol.json',p)
    print(json.dumps({'frozen':True,'sources':100,'sample_hash':p['samples_hash'],'new_generation':False}))


def checked(root):
    p=load(root/'protocol.json')
    require(p['method']==METHOD and p['source_manifest']==source_manifest(),'Frozen source/method changed')
    for name,h in p['inputs'].items():require(sha(root/name)==h,'Frozen input changed: '+name)
    samples=load(root/'samples.json');require(digest(samples)==p['samples_hash'],'Source samples changed')
    return p,samples


def preflight(args):
    from transformers import AutoTokenizer
    from tableqa.models import ReplayModel
    p,samples=checked(args.root)
    verify_official(samples,load(args.root/'selection.json'),load(args.root/'blocked-identities.json'),args.root/'official-train.zip')
    teacher=AutoTokenizer.from_pretrained(args.teacher_tokenizer,local_files_only=True)
    qa=AutoTokenizer.from_pretrained(args.qa_tokenizer,local_files_only=True)
    rows=[]
    for sample in samples:
        req=request(sample);fixture={'conditions':[sample['question'].strip()],'unresolved':False,'issues':[]}
        declared=parse(sample,json.dumps(fixture),req['binding']);messages=planning_messages(sample,declared,cfg())
        prepared=collect(sample,ReplayModel([fixture,{'operations':[{'op':'Generate_key_rows_abstract'}]}]),
                         ReplayModel([]),cfg(),preparation_only=True)
        require(prepared['preparation']['generation_trace'][0]['messages']==messages,'Real plan entry messages differ')
        completed=complete(sample,prepared,ReplayModel([{'answer':sample['reference']}]),cfg())
        require(replay(sample,completed,cfg())['passed'],'CPU closed-loop replay failed')
        row={'id':sample['id'],'fixture':'whole-question+whole-table, not generated clauses/evidence'}
        for phase,visible,tok in [('conditions',req['messages'],teacher),('plan_fixture',messages,teacher),('qa_fixture',completed['prediction']['initial_messages'],qa)]:
            ids=tok.apply_chat_template(visible,tokenize=True,add_generation_prompt=True)
            row[phase]={'input_tokens':len(ids),'ids_hash':digest(ids),'messages_hash':digest(visible)}
        rows.append(row)
    path=args.root/'cpu-preflight.json';require(not path.exists(),'Existing preflight; preserve original proof')
    save(path,{'passed':True,'sources':100,'cases':rows,'new_generation':False,'model_weights_loaded':False,
               'semantic_approved':0,'future_output_lengths':None,'protocol_hash':digest(p)})
    print(json.dumps({'passed':True,'sources':100,'overflow':{k:sum(r[k]['input_tokens']>3584 for r in rows) for k in ['conditions','plan_fixture','qa_fixture']},'new_generation':False}))


def verify_models(root,p):
    """服务器完整模型文件与适配器校验，不改变精度、量化或原检查点。"""
    for role in ['teacher','qa']:
        model=Path(p['models'][role]['model'])
        for name,h in p['model_files'][role].items():require(sha(model/name)==h,'Model file changed: '+role+'/'+name)
    from scripts.train_accuracy_qa import adapter_hash
    require(adapter_hash(p['models']['qa']['adapter'])==p['qa_adapter_hash'],'Original QA adapter differs')
    require(load(Path(p['models']['teacher']['model'])/'config.json')['num_hidden_layers']==64,'Teacher placement layer count differs')


def _run(args):
    import torch
    from tableqa.models import make_model
    p,samples=checked(args.root)
    require(torch.cuda.is_available() and torch.cuda.device_count()==1,'Exactly one visible GPU required; CUDA_VISIBLE_DEVICES=0')
    proof=load(args.root/'cpu-preflight.json');require(proof['passed'] and proof['protocol_hash']==digest(p),'CPU proof differs')
    verify_models(args.root,p)
    role='teacher' if args.phase=='teacher' else 'qa'
    if role=='qa':
        require(all((args.root/'teacher'/f'{i:03}.json').exists() for i in range(args.limit)),'Teacher batch must finish before QA')
    free,total=torch.cuda.mem_get_info(0)
    require(free>=(40 if role=='teacher' else 12)*1024**3,'Insufficient single-GPU headroom')
    # 每个阶段是独立进程，仅加载一套权重；阶段结束后不保留跨阶段模型对象。
    pending=[i for i in range(args.limit) if not (args.root/role/f'{i:03}.json').exists()]
    model=None;load_seconds=0.
    if pending:
        before=time.time();model=make_model(p['models'][role]);load_seconds=time.time()-before
    new_calls=0
    for i,sample in enumerate(samples[:args.limit]):
        path=args.root/role/f'{i:03}.json';binding=digest([p,role,sample])
        if path.exists():
            item=load(path);require(item['binding']==binding,'Resume source/protocol differs');replay(sample,item['record'],cfg());continue
        if role=='teacher':record=collect(sample,model,None,cfg(),preparation_only=True)
        else:
            item=load(args.root/'teacher'/f'{i:03}.json')
            require(item['binding']==digest([p,'teacher',sample]),'Teacher parent binding differs')
            record=complete(sample,item['record'],model,cfg())
        require(replay(sample,record,cfg())['passed'],'Actual result replay failed')
        save(path,{'binding':binding,'record':record})
        new_calls+=sum(e['phase']=='qa' for e in record['generation_trace']) if role=='qa' else len(record['generation_trace'])
        save(args.root/'progress.json',{'phase':role,'completed_prefix':i+1,'registered_denominator':100,'new_calls_this_run':new_calls})
        print(json.dumps({'phase':role,'index':i+1,'source':sample['id'],'status':record['status']}),flush=True)
    save(args.root/f'{role}-prefix-{args.limit}-status.json',{'completed_prefix':args.limit,'registered_denominator':100,
         'new_calls_this_run':new_calls,'model_load_seconds':load_seconds,'all100_complete':args.limit==100,'formal_training':False})


def run(args):
    """阶段租约防止teacher/QA同时驻留；残留租约不自动清理或重启。"""
    import os
    import gc
    lease=args.root/'active-stage.json'
    proc=Path(f'/proc/{os.getpid()}/stat')
    start=proc.read_text().rsplit(')',1)[1].split()[19] if proc.exists() else None
    with lease.open('x',encoding='utf-8') as f:
        json.dump({'pid':os.getpid(),'start_ticks':start,'phase':args.phase,'limit':args.limit,'started':time.time()},f)
    success=False
    try:
        _run(args);success=True
    finally:
        gc.collect()
        import torch
        if torch.cuda.is_available():torch.cuda.empty_cache()
        if success:lease.unlink()


def export(args):
    p,samples=checked(args.root);require(not args.output.exists(),'Existing export')
    episodes=[];coverage=[]
    for i,sample in enumerate(samples):
        item=load(args.root/'qa'/f'{i:03}.json');require(item['binding']==digest([p,'qa',sample]),'QA source binding differs')
        record=item['record'];replay(sample,record,cfg())
        declared=record['declaration'] or {};prepared=record['preparation'] or {}
        episodes.append({'sample':sample,'conditions':declared.get('conditions',[]),'operations':prepared.get('operations',[]),
                         'provenance':{'method':METHOD,'collection_hash':digest(record),'semantic_approved':False,
                                       'qa_status':record['prediction']['status'] if record['prediction'] else 'not_called'}})
        coverage.append({'id':sample['id'],'collection_status':record['status'],'failure_stage':record['failure_stage'],
                         'training_approved':False})
    args.output.mkdir(parents=True);write_jsonl(args.output/'episodes.jsonl',episodes);write_jsonl(args.output/'coverage.jsonl',coverage)
    save(args.output/'report.json',{'attempts':100,'human_approved':0,'automatic_training_approved':0,'source_protocol_hash':digest(p)})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='phase',required=True)
    f=sub.add_parser('freeze');f.add_argument('--sources',type=Path,required=True);f.add_argument('--archive',type=Path,required=True);f.add_argument('--model-proof',type=Path,required=True)
    c=sub.add_parser('preflight');c.add_argument('--teacher-tokenizer',required=True);c.add_argument('--qa-tokenizer',required=True)
    for phase in ['teacher','qa']:
        stage=sub.add_parser(phase);stage.add_argument('--limit',type=int,choices=[1,20,100],default=100)
    e=sub.add_parser('export');e.add_argument('--output',type=Path,required=True)
    for parser in [f,c,*[sub.choices[n] for n in ['teacher','qa']],e]:parser.add_argument('--root',type=Path,required=True)
    a=p.parse_args()
    if a.phase=='freeze':freeze(a)
    elif a.phase=='preflight':preflight(a)
    elif a.phase=='export':export(a)
    else:run(a)
