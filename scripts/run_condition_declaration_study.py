"""P0开发60题声明重抽取：冻结、真实token预检、有限生成和独立解码重放。"""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import time

from scripts.run_component_train_pilot import sha, load, save, require, TokenAuditedModel
from tableqa.condition_declarations import VERSION, request, declare
from tableqa.data import digest


def freeze(workspace, root):
    require(not root.exists(), 'Preserve existing study')
    sample_path=workspace/'runs/thesis-20261111-acceptance/chapter3-dev60.jsonl'
    raw=[json.loads(s) for s in sample_path.read_text(encoding='utf-8').splitlines()]
    samples=[{k:s[k] for k in ('dataset','id','split','question','table')} for s in raw]
    require(Counter((s['dataset'],s['split']) for s in samples)=={
        (d,'validation'):20 for d in ('wikitq','tabfact','fetaqa')},'Only original development60 allowed')
    requests=[request(s) for s in samples]
    previous=load(workspace/'runs/p0-condition-prefix-review-v2-20261201/summary.json')
    require(digest(requests)==previous['request_bundle_hash'],'Previously prepared messages changed')
    teacher=load(workspace/'configs/retained_method_20261123.json')['teacher_model']
    original=load(workspace/'runs/hitab-protected-study-ready-20261201/selected/proposal.json')
    manifest={}
    for directory in ('tableqa','scripts'):
        for path in sorted((workspace/directory).rglob('*.py')):
            rel=path.relative_to(workspace).as_posix()
            destination=root/'source'/rel;destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,destination);manifest[rel]=sha(destination)
    save(root/'source/source-manifest.json',manifest)
    save(root/'samples.json',samples);save(root/'requests.json',requests)
    protocol={'method':VERSION,'samples_hash':digest(samples),
        'requests_hash':digest(requests),'source_manifest_hash':digest(manifest),
        'original_development_source_sha256':sha(sample_path),
        'teacher':teacher,'model_files':original['model_files']['teacher'],
        'questions':60,'max_generation_attempts':60,'repairs':0,'training':False,
        'new_plans':False,'qa_calls':0,'confirmation_or_test':False,
        'production_configuration_frozen':False,'human_review_complete':False}
    save(root/'protocol.json',{**protocol,'protocol_hash':digest(protocol)})


def bootstrap(root):
    p=load(root/'protocol.json');samples=load(root/'samples.json');requests=load(root/'requests.json')
    body=dict(p);expected=body.pop('protocol_hash')
    require(digest(body)==expected,'Frozen protocol changed')
    require(p['method']==VERSION and p['samples_hash']==digest(samples) and
            p['requests_hash']==digest(requests),'Frozen inputs changed')
    require(len(samples)==60 and len({(s['dataset'],s['id']) for s in samples})==60 and
            Counter((s['dataset'],s['split']) for s in samples)=={
                (d,'validation'):20 for d in ('wikitq','tabfact','fetaqa')},'Source scope changed')
    require(requests==[request(s) for s in samples],'Actual entry messages differ')
    manifest=load(root/'source/source-manifest.json')
    require(digest(manifest)==p['source_manifest_hash'],'Frozen source manifest changed')
    executed=Path(__file__).resolve().parents[1]
    for name,expected in manifest.items():
        require(sha(executed/name)==expected,'Executed source changed: '+name)
    cfg=p['teacher']
    require(cfg['backend']=='local' and cfg['model']=='/memory/tableqa/models/Qwen2.5-32B-Instruct-5ede1c97' and
            cfg['device_map']=='balanced' and 'adapter' not in cfg and
            cfg['max_input_tokens']==3584 and cfg['max_new_tokens']==512 and cfg['seed']==42 and
            p['max_generation_attempts']==60 and p['repairs']==0 and p['qa_calls']==0 and
            not p['training'] and not p['confirmation_or_test'],'Frozen budget changed')
    return p,samples,requests


def verify_response(tok, req, budget, response, *, expected_backend='local'):
    """核验返回张量及JSON停止处理；禁止把回放后端记录当真实生成凭证。"""
    require(response['backend']==expected_backend,'Unexpected generation backend')
    actual=tok.apply_chat_template(req['messages'],tokenize=True,add_generation_prompt=True)
    require(actual==budget['input_token_ids']==response['input_token_ids'],'Actual message/token replay differs')
    output=response['output_token_ids'];raw=tok.decode(output,skip_special_tokens=True)
    from tableqa.models import first_object_end
    end=first_object_end(raw)
    require(raw==response['raw_text'] and response['text']==(raw[:end] if end is not None else raw),
            'Actual output decode differs')
    require(len(actual)==response['input_tokens'] and len(output)==response['output_tokens'] and len(output)<=512,
            'Actual generation count differs')


def preflight(root, tokenizer_path, server=False):
    from transformers import AutoTokenizer
    p,samples,requests=bootstrap(root)
    for name in ('tokenizer.json','tokenizer_config.json','merges.txt','vocab.json'):
        require(sha(tokenizer_path/name)==p['model_files'][name],'Original tokenizer identity changed')
    if server:
        for name,expected in p['model_files'].items():
            require(sha(Path(p['teacher']['model'])/name)==expected,'Original teacher identity changed: '+name)
    tok=AutoTokenizer.from_pretrained(str(tokenizer_path),local_files_only=True,trust_remote_code=False)
    cases=[]
    for req in requests:
        ids=tok.apply_chat_template(req['messages'],tokenize=True,add_generation_prompt=True)
        cases.append({'binding':req['binding'],'messages_hash':req['messages_hash'],
                      'input_token_ids':ids,'input_tokens':len(ids),'fits':len(ids)<=3584})
    result={'questions':60,'maximum_input':max(r['input_tokens'] for r in cases),
            'over_budget':sum(not r['fits'] for r in cases),'cases_hash':digest(cases),
            'new_model_calls':0,'server_model_files_verified':server}
    if server:
        require(cases==load(root/'token-cases.json'),'Server actual input IDs differ from local preflight')
        save(root/'server-preflight.json',result)
    else:
        require(not (root/'token-cases.json').exists(),'Preserve preflight')
        save(root/'token-cases.json',cases);save(root/'local-preflight.json',result)
    return result


def run(root):
    p,samples,requests=bootstrap(root)
    require(load(root/'server-preflight.json')['server_model_files_verified'],'Server preflight required')
    require(not (root/'results').exists(),'Do not restart existing generation')
    require(not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),
            'GPU already occupied')
    cases=load(root/'token-cases.json')
    require(digest(cases)==load(root/'server-preflight.json')['cases_hash'],'Preflight cases changed')
    (root/'results').mkdir()
    save(root/'queue-status.json',{'phase':'loading_teacher','completed':0,'time':time.time()})
    from tableqa.models import make_model
    model=TokenAuditedModel(make_model(p['teacher']))
    for i,(sample,req,budget) in enumerate(zip(samples,requests,cases)):
        start=time.perf_counter()
        if not budget['fits']:
            record={'binding':req['binding'],'messages_hash':req['messages_hash'],
                    'status':'input_context_limit','hard_check_eligible':False}
        else:
            record=declare(sample,model)
            if 'response' in record:
                require(record['response']['input_token_ids']==budget['input_token_ids'],
                        'Actual model input IDs differ from preflight')
        record['elapsed_seconds']=time.perf_counter()-start
        save(root/'results'/f'{i:02d}.json',record)
        save(root/'queue-status.json',{'phase':'declarations','completed':i+1,'time':time.time()})
    save(root/'queue-status.json',{'phase':'generated_pending_replay','completed':60,'time':time.time()})


def verify(root,tokenizer_path):
    from transformers import AutoTokenizer
    p,samples,requests=bootstrap(root)
    for name in ('tokenizer.json','tokenizer_config.json','merges.txt','vocab.json'):
        require(sha(tokenizer_path/name)==p['model_files'][name],'Verification tokenizer identity changed')
    tok=AutoTokenizer.from_pretrained(str(tokenizer_path),local_files_only=True,trust_remote_code=False)
    cases=load(root/'token-cases.json')
    require(len(cases)==60 and digest(cases)==load(root/'local-preflight.json')['cases_hash'],'Budget cases changed')
    require(len(list((root/'results').glob('*.json')))==60,'Full denominator required')
    counts=Counter();attempts=0;returned=0
    for i,(sample,req,budget) in enumerate(zip(samples,requests,cases)):
        record=load(root/'results'/f'{i:02d}.json');counts[record['status']]+=1
        require(record['binding']==req['binding'] and record['messages_hash']==req['messages_hash'],'Result source changed')
        if not budget['fits']:
            require(record['status']=='input_context_limit' and 'response' not in record,'Overflow silently generated')
            continue
        attempts+=1
        if record['status']=='generation_failed':
            require('response' not in record and 'error' in record,'Invalid backend failure record')
            continue
        response=record['response'];returned+=1
        verify_response(tok,req,budget,response)
        class Recorded:
            def generate(self,messages):
                require(messages==req['messages'],'Actual declaration messages differ')
                return response
        replay=declare(sample,Recorded());observed={k:v for k,v in record.items() if k!='elapsed_seconds'}
        require(replay==observed,'Declaration parser verdict replay differs')
    require(attempts<=60,'Generation budget exceeded')
    result={'questions':60,'attempts':attempts,'returned':returned,'status_counts':dict(counts),
            'records_replayed':60,'actual_token_decode_messages_verified':True,
            'semantic_correctness':'not_proven','human_review_complete':False,
            'accuracy_improvement_proven':False,'automatic_training_approval':False}
    save(root/'independent-replay.json',result)
    save(root/'terminal-status.json',{'phase':'condition_declarations_replayed','exit_code':0,'time':time.time()})
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['freeze','preflight','run','verify'])
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--workspace',type=Path,default=Path('.'))
    parser.add_argument('--tokenizer',type=Path)
    parser.add_argument('--server',action='store_true')
    args=parser.parse_args();root=args.root.resolve()
    if args.mode=='freeze': freeze(args.workspace.resolve(),root)
    elif args.mode=='preflight': print(preflight(root,args.tokenizer,args.server))
    elif args.mode=='run': run(root)
    else: print(verify(root,args.tokenizer))
