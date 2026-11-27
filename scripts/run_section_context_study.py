"""仅在原开发集固定3B／R2教师链上测试章节标题，不改变正在训练的7B。"""
import argparse
import gc
import hashlib
import importlib.util
from pathlib import Path
import sys
import time

from tableqa.data import digest,read_jsonl,write_jsonl
from tableqa.representation import restored_rows
from tableqa.reporting import compare_freeform
from tableqa.models import make_model
from scripts.run_accuracy_study import cfg,source_hash,score
from scripts.run_representation_study import load,save,filename
from scripts.verify_representation_study import Recorded,stable_equal,trace_equal,metric_equal


def require(ok,message):
    if not ok:raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def module():
    spec=importlib.util.spec_from_file_location('tableqa.context_study',Path(__file__).with_name('context_study.py'))
    value=importlib.util.module_from_spec(spec);sys.modules[spec.name]=value;spec.loader.exec_module(value)
    return value


def adapter_identity(path):
    path=Path(path)
    return digest({n:sha(path/n) for n in ['adapter_config.json','adapter_model.safetensors']})


def freeze(args):
    from transformers import AutoTokenizer
    root=args.root;require(not (root/'protocol.json').exists(),'Preserve existing context freeze')
    baseline_inputs=load(args.baseline/'inputs.json')
    for name,value in baseline_inputs['files'].items():
        require(sha(args.baseline/name)==value,'Baseline inputs changed')
    raw=args.raw.read_bytes()
    blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    require(blob=='4408edee95173a1270e0367a9c6e67388c734084','Official dev Git blob differs')
    official=read_jsonl(args.raw);require(len(official)==1001,'Wrong official dev split')
    indexed={str(r['feta_id']):r for r in official}
    require(len(indexed)==len(official),'Duplicate official dev ID')
    samples=read_jsonl(args.baseline/'samples.jsonl');preps=read_jsonl(args.baseline/'preparations.jsonl')
    baseline=read_jsonl(args.baseline/'baseline.jsonl');require(len(samples)==len(preps)==len(baseline)==100,'Incomplete control')
    sections={};coverage=[]
    for s,p,b in zip(samples,preps,baseline):
        r=indexed[s['id']]
        require(s['dataset']=='fetaqa' and s['split']=='validation','Original development only')
        require(s['question']==r['question'] and s['reference']==r['answer'] and s['title']==r['table_page_title'], 'Official sample identity differs')
        require(s['table']=={'headers':r['table_array'][0],'rows':r['table_array'][1:]},'Official table differs')
        require(s['id']==b['id'] and b['common_preparation_hash']==digest(p),'Baseline preparation differs')
        title=r.get('table_section_title')
        require(title is None or isinstance(title,str),'Invalid public metadata')
        sections[s['id']]=title
    config=baseline_inputs['baseline_protocol']['qa_model']
    identity=adapter_identity(config['adapter'])
    require(identity==baseline_inputs['baseline_protocol']['qa_adapter_hash'],'Baseline weights changed')
    tokenizer=AutoTokenizer.from_pretrained(config['model'],local_files_only=True)
    study=module()
    for s,p,b in zip(samples,preps,baseline):
        if p['status']!='prepared':continue
        rows=restored_rows(s,p)
        expected=study.messages(s,rows,'table',None)
        require(expected==b['initial_messages'],'Baseline QA prompt failed exact reconstruction')
        actual=study.messages(s,rows,'table',sections[s['id']])
        coverage.append({'id':s['id'],'tokens':len(tokenizer.apply_chat_template(actual,tokenize=True,add_generation_prompt=True))})
    root.mkdir(parents=True,exist_ok=True)
    for name,rows in [('samples.jsonl',samples),('preparations.jsonl',preps),('baseline.jsonl',baseline)]:
        write_jsonl(root/name,rows)
    save(root/'sections.json',sections)
    save(root/'tokenizer-preflight.json',{'prepared':len(coverage),'nonempty_sections':sum(bool(x) for x in sections.values()),
        'max_input':max(r['tokens'] for r in coverage),'over_budget':sum(r['tokens']>3584 for r in coverage),'rows':coverage})
    names=['samples.jsonl','preparations.jsonl','baseline.jsonl','sections.json','tokenizer-preflight.json']
    save(root/'protocol.json',{'method':'fetaqa-section-readout-v1','source_hash':source_hash(),
        'entry_sha256':sha(__file__),'module_sha256':sha(Path(__file__).with_name('context_study.py')),
        'files':{n:sha(root/n) for n in names},'qa_model':config,'adapter_identity':identity,
        'official_dev_sha256':sha(args.raw),'official_dev_git_blob':blob,
        'intervention':'QA section_title only; same 3B, fixed R2 plans; no new training',
        'physical_gpu':1,'parallel_gpu0_job':'7B training; training walltime is not isolated',
        'formal_test':False,'new_confirmation_used':False,'human_factuality':None})
    preflight=load(root/'tokenizer-preflight.json')
    print('context_freeze_verified',{k:v for k,v in preflight.items() if k!='rows'},flush=True)


def check(root):
    p=load(root/'protocol.json')
    require(p['source_hash']==source_hash() and p['entry_sha256']==sha(__file__),'Context code changed')
    require(p['module_sha256']==sha(Path(__file__).with_name('context_study.py')),'Context module changed')
    for name,value in p['files'].items():require(sha(root/name)==value,'Context input changed: '+name)
    require(adapter_identity(p['qa_model']['adapter'])==p['adapter_identity'],'QA weights changed')
    return p


def run(args):
    from transformers import AutoTokenizer
    root=args.root;p=check(root);study=module()
    samples=read_jsonl(root/'samples.jsonl');preps=read_jsonl(root/'preparations.jsonl');sections=load(root/'sections.json')
    save(root/'status.json',{'state':'qa_inference','time':time.time()})
    model=make_model(p['qa_model'])
    save(root/'warmup.json',model.generate([{'role':'system','content':'Return JSON.'},{'role':'user','content':'Return {"ready":true}.'}]))
    rows=[]
    for i,(s,prep) in enumerate(zip(samples,preps)):
        path=root/'candidate/cases'/filename(i,s);identity=digest([p,s,prep])
        if path.exists():
            item=load(path);require(item['binding']==identity,'Context resume differs');pred=item['prediction']
        else:
            pred=study.answer_with_section(s,prep,model,cfg(),sections[s['id']])
            save(path,{'binding':identity,'prediction':pred})
        rows.append(pred);save(root/'progress.json',{'index':i+1,'n':100});print('context_qa',i+1,flush=True)
    write_jsonl(root/'candidate/predictions.jsonl',rows)
    del model;gc.collect()
    import torch
    torch.cuda.empty_cache()
    require(__debug__,'Replay requires Python without -O')
    tokenizer=AutoTokenizer.from_pretrained(p['qa_model']['model'],local_files_only=True)
    for s,prep,pred in zip(samples,preps,rows):
        recorded=Recorded(pred['generation_trace'],tokenizer,pred['failure'])
        rebuilt=study.answer_with_section(s,prep,recorded,cfg(),sections[s['id']]);recorded.finished()
        stable_equal(rebuilt,pred,['status','failure','answer','initial_messages','common_preparation_hash','method_hash'])
        trace_equal(rebuilt['generation_trace'],pred['generation_trace']);metric_equal(rebuilt['metrics'],pred['metrics'])
    baseline=read_jsonl(root/'baseline.jsonl')
    write_jsonl(root/'base/predictions.jsonl',baseline)
    a,am,_=score(root,'base',samples,args.repair);b,bm,_=score(root,'candidate',samples,args.repair)
    check(root)
    save(root/'report.json',{'passed':True,'base':am,'candidate':bm,'paired':compare_freeform(a,b,samples,1000,2079),
        'candidate_qa_replayed':100,'baseline_provenance':'previously verified fixed 3B R2 control; prompts reconstructed at freeze',
        'teacher_cost_reused':True,'new_end_to_end_latency_measured':False,
        'formal_test':False,'new_confirmation_used':False,'human_factuality':None})
    save(root/'status.json',{'state':'development_verified','time':time.time()})


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('phase',choices=['freeze','run'])
    for name in ['root','baseline','raw','repair']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    try:
        freeze(args) if args.phase=='freeze' else run(args)
    except Exception as exc:
        save(args.root/'status.json',{'state':'failed','error':repr(exc),'time':time.time()});raise


if __name__=='__main__':main()
