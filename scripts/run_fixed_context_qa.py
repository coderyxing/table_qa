"""固定归档计划的5题QA诊断：freeze/smoke无模型，run须独立绑定授权。"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import time


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):
    value=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024*1024),b''):
            value.update(chunk)
    return value.hexdigest()


def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');temporary.replace(path)


def require(condition,message):
    if not condition:raise ValueError(message)


def build_cases(sources,records,qa_variant='r2_policy_context',qa_baseline=None):
    """仅按参数可执行性与提示逐字一致决定分支，不查看答案对错。"""
    from tableqa.component_runtime import strict_object
    from tableqa.component_chain import run_component_chain
    from tableqa.core import TableState,ExecutionError
    from tableqa.data import digest
    if qa_variant=='r2_policy_context':
        from tableqa.r2_policy_messages import qa_messages as original_qa
        qa_messages=lambda sample,ops:original_qa(sample,ops,'source_rows')
    elif qa_variant=='r2_scope_contract':
        from tableqa.scope_contract import qa_messages
    else:raise ValueError('Unknown fixed QA variant')
    require(len(sources)==len(records)==20,'Preserve all20questions')
    if qa_baseline is not None:require(len(qa_baseline)==20,'Preserve all20baseline records')
    cases=[]
    for i,(source,record) in enumerate(zip(sources,records)):
        sample=source['public_sample']
        require(record['sample_hash']==digest(sample) and record['id']==sample['id'],'Source binding differs')
        baseline=record if qa_baseline is None else qa_baseline[i]
        if qa_baseline is not None:
            require(baseline['id']==sample['id'] and baseline['upstream_record_hash']==digest(record),
                    'Baseline QA is not bound to the same recorded teacher input')
        case={'id':sample['id'],'upstream_record_hash':digest(record),'public_sample':sample,
              'source_sample_hash':source['source_sample_hash'],'action':'plan_unavailable',
              'old_status':baseline['status'],'old_answer':baseline['answer'],'old_failure':baseline['failure']}
        if qa_baseline is not None:case['baseline_qa_record_hash']=digest(baseline)
        attempts=[e for e in record['generation_trace'] if e['phase']=='plan']
        for index,entry in enumerate(attempts):
            try:
                value=strict_object(entry['response']['text'])
                if set(value)!={'operations'}:continue
                operations=value['operations']
                run_component_chain(TableState.from_table(sample['table']),operations,component_schema='mixed-v2')
                messages,trace=qa_messages(sample,operations)
            except (ExecutionError,ValueError,KeyError,TypeError):continue
            require(index in (0,1),'Recorded teacher repair exceeds budget')
            previous=[e for e in record['generation_trace'] if e['phase']=='qa']
            prior_operations=record['operations']
            if qa_baseline is not None and baseline['action']=='new_qa':
                previous=baseline['qa_generation_trace'];prior_operations=baseline['operations']
            reuse=bool(previous and previous[0]['messages']==messages and prior_operations==operations)
            case.update(action='reuse_qa' if reuse else 'new_qa',operations=operations,execution_trace=trace,
                        selected_attempt=index,teacher_response_hash=digest(entry['response']),
                        expected_messages=messages,max_new_qa_calls=0 if reuse else 2-index)
            if reuse:
                case['cached_qa_trace']=previous
            break
        cases.append(case)
    return cases


def freeze(workspace,root,qa_variant='r2_policy_context'):
    from tableqa.data import digest
    from tableqa.fixed_context_qa import method_spec
    from tableqa.component_feedback import repair_messages
    from tableqa.core import ExecutionError
    from transformers import AutoTokenizer
    upstream=workspace/'runs/r2-mixed-train-execution-20261120/final-verified'
    for name,expected in load(upstream/'archive-manifest.json').items():
        require(sha(upstream/name)==expected,'Upstream archive changed: '+name)
    sources=load(upstream/'public-samples.json');old=load(upstream/'proposal.json')
    records=[load(upstream/'results'/f'{i:02d}.json') for i in range(20)]
    require([digest(r) for r in records]==load(upstream/'independent-replay.json')['record_hashes'],'Upstream replay differs')
    baseline_records=None;baseline_metadata=None
    if qa_variant=='r2_scope_contract':
        base=workspace/'runs/fixed-context-qa-execution-20261120/final-verified'
        for name,expected in load(base/'archive-manifest.json').items():
            require(sha(base/name)==expected,'Latest QA baseline archive changed: '+name)
        base_proposal=load(base/'proposal.json')
        require(base_proposal['method']==method_spec(),'Latest QA baseline method changed')
        for key in ['qa_base','qa_adapter','qa_adapter_identity','seed','precision','decode','input_budget','generation_budget']:
            require(base_proposal[key]==old[key],'Baseline model/decoding differs: '+key)
        baseline_records=[load(base/'results'/f'{i:02d}.json') for i in range(20)]
        hashes=[digest(r) for r in baseline_records]
        require(hashes==load(base/'independent-replay.json')['record_hashes'],'Latest QA replay binding differs')
        baseline_metadata={'proposal_hash':base_proposal['proposal_hash'],'method':base_proposal['method'],
                           'record_hashes':hashes,'qa_identity':load(base/'model-identity.json')}
    cases=build_cases(sources,records,qa_variant,baseline_records)
    counts={key:sum(c['action']==key for c in cases) for key in ['new_qa','reuse_qa','plan_unavailable']}
    require(counts=={'new_qa':5,'reuse_qa':13,'plan_unavailable':2},'Reviewed QA scope changed')
    require(sum(c.get('max_new_qa_calls',0) for c in cases)==9,'Reviewed call cap changed')
    cache=workspace/'runs/hitab-extension-20261117/qa-tokenizer'
    for name,item in load(cache/'verification.json')['files'].items():require(sha(cache/name)==item['sha256'],'Tokenizer changed')
    tokenizer=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    count=lambda m:len(tokenizer.apply_chat_template(m,tokenize=True,add_generation_prompt=True))
    for case in cases:
        if case['action']=='plan_unavailable':continue
        case['input_tokens']=count(case['expected_messages'])
        case['repair_input_tokens']=count(repair_messages(case['expected_messages'],ExecutionError('QA_SCHEMA: expected answer')))
        require(max(case['input_tokens'],case['repair_input_tokens'])<=3584,'QA input budget exceeded')
    proposal={k:old[k] for k in ['qa_base','qa_adapter','qa_adapter_identity','source_sha256']}
    proposal.update(method=method_spec(qa_variant),qa_variant=qa_variant,
        scope='same20train fixed recorded plans;5new QA,13byte-identical reuse,2plan failures',
        samples_hash=digest(sources),cases_hash=digest(cases),counts=counts,max_new_generation_calls=9,
        new_teacher_calls=0,training=False,expansion=False,dev_confirmation_test=False,warmup=0,
        input_budget=3584,generation_budget=512,seed=42,precision='BF16',decode='greedy',
        upstream_proposal_hash=old['proposal_hash'],upstream_record_hashes=[digest(r) for r in records],
        interpretation=('five paired fixed-plan QA contract cases; planner contract not tested; not end-to-end accuracy'
                        if baseline_records is not None else 'QA view diagnostic and one unpaired policy-recovery case; not new end-to-end accuracy'))
    if baseline_metadata is not None:proposal['baseline_qa_metadata_hash']=digest(baseline_metadata)
    proposal['proposal_hash']=digest(proposal)
    require(not root.exists(),'Preserve previous fixed QA freeze');root.mkdir(parents=True)
    for path in sorted((workspace/'tableqa').glob('*.py')):
        target=root/'source/tableqa'/path.name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
    shutil.copyfile(__file__,root/'runner.py')
    shutil.copyfile(workspace/'scripts/run_component_train_pilot.py',root/'pilot_common.py')
    shutil.copyfile(cache/'official-metadata.json',root/'qa-metadata.json')
    save(root/'proposal.json',proposal);save(root/'public-samples.json',sources)
    save(root/'cases.json',cases);save(root/'upstream-records.json',records)
    if baseline_metadata is not None:
        save(root/'baseline-qa-records.json',baseline_records);save(root/'baseline-qa-metadata.json',baseline_metadata)
    manifest={p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
    save(root/'input-manifest.json',manifest)
    save(root/'freeze.json',{'proposal_hash':proposal['proposal_hash'],'input_manifest_hash':digest(manifest),
                            'files':len(manifest),'execution_approved':False,'new_real_calls':0})
    print(json.dumps(load(root/'freeze.json')))


def common(root,approved_manifest=None):
    manifest=load(root/'input-manifest.json')
    identity=hashlib.sha256(json.dumps(manifest,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    require(identity==load(root/'freeze.json')['input_manifest_hash'],'Frozen manifest changed')
    if approved_manifest is not None:require(identity==approved_manifest,'Authorized fixed QA bundle changed')
    for name,expected in manifest.items():
        path=(root/name).resolve()
        require(path.is_relative_to(root) and sha(path)==expected,'Frozen input changed: '+name)
    api=runpy.run_path(str(root/'pilot_common.py'))
    # 通用bootstrap在执行冻结包代码前逐字核对完整输入manifest。
    proposal,sources=api['bootstrap'](root,expected_manifest=approved_manifest)
    from tableqa.data import digest
    from tableqa.fixed_context_qa import method_spec
    unsigned=dict(proposal);expected=unsigned.pop('proposal_hash')
    variant=proposal.get('qa_variant','r2_policy_context')
    require(digest(unsigned)==expected and proposal['method']==method_spec(variant),'Method/proposal changed')
    require((variant=='r2_scope_contract')==('baseline_qa_metadata_hash' in proposal),
            'QA contract comparison must bind its latest baseline')
    cases=load(root/'cases.json');records=load(root/'upstream-records.json')
    require(digest(cases)==proposal['cases_hash'] and [digest(r) for r in records]==proposal['upstream_record_hashes'],'Frozen cases changed')
    baseline=None
    if 'baseline_qa_metadata_hash' in proposal:
        metadata=load(root/'baseline-qa-metadata.json');baseline=load(root/'baseline-qa-records.json')
        require(digest(metadata)==proposal['baseline_qa_metadata_hash'] and
                [digest(r) for r in baseline]==metadata['record_hashes'],'Latest QA baseline changed')
    rebuilt=build_cases(sources,records,variant,baseline)
    # token预算字段仅来自预检；重新构造选择逻辑及全部模型可见消息。
    stripped=[{k:v for k,v in c.items() if k not in ('input_tokens','repair_input_tokens')} for c in cases]
    require(rebuilt==stripped,'Fixed-plan routing differs')
    require(proposal['max_new_generation_calls']==9 and proposal['counts']=={'new_qa':5,'reuse_qa':13,'plan_unavailable':2},'Wrong fixed QA scope')
    return api,proposal,cases


def qa_identity(root,proposal):
    """只核验本轮要加载的原3B权重与适配器，不加载教师。"""
    from tableqa.data import digest
    official=load(root/'qa-metadata.json');require(official['sha']=='aa8e72537993ba99e69dfaafa59ed015b17504d1','Wrong official QA revision')
    indexed={e['rfilename']:e for e in official['siblings']}
    names=['config.json','generation_config.json','model.safetensors.index.json','tokenizer.json','tokenizer_config.json','vocab.json','merges.txt']
    names+=sorted(n for n in indexed if n.startswith('model-') and n.endswith('.safetensors'))
    checked={}
    for name in names:
        entry=indexed[name];path=Path(proposal['qa_base'])/name
        require(path.stat().st_size==entry['size'],'QA runtime size changed: '+name)
        actual=sha(path)
        if entry.get('lfs'):require(actual==entry['lfs']['sha256'],'QA weight SHA changed: '+name)
        else:
            raw=path.read_bytes();require(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==entry['blobId'],'QA runtime blob changed: '+name)
        checked[name]=actual
    adapter={n:sha(Path(proposal['qa_adapter'])/n) for n in ['adapter_config.json','adapter_model.safetensors']}
    require(digest(adapter)==proposal['qa_adapter_identity'],'QA adapter changed')
    return {'base':checked,'adapter':adapter,'adapter_identity':digest(adapter)}


def preflight(root,cache=None):
    _,proposal,cases=common(root)
    from transformers import AutoTokenizer
    from tableqa.component_feedback import repair_messages
    from tableqa.core import ExecutionError
    tokenizer=AutoTokenizer.from_pretrained(str(cache or proposal['qa_base']),local_files_only=True,trust_remote_code=False)
    count=lambda m:len(tokenizer.apply_chat_template(m,tokenize=True,add_generation_prompt=True))
    for c in cases:
        if c['action']=='plan_unavailable':continue
        require(count(c['expected_messages'])==c['input_tokens']<=3584,'QA tokenizer/messages differ')
        require(count(repair_messages(c['expected_messages'],ExecutionError('QA_SCHEMA: expected answer')))==c['repair_input_tokens']<=3584,'QA repair budget differs')
    return tokenizer


def generate(root,model,tokenizer,synthetic=False):
    _,proposal,cases=common(root)
    from tableqa.fixed_context_qa import run_fixed_qa
    from tableqa.data import digest
    output=root/('cpu-smoke' if synthetic else 'results')
    require(not (output/'00.json').exists(),'Never restart fixed QA results')
    used=0
    for i,c in enumerate(cases):
        if c['action']=='new_qa':
            result=run_fixed_qa(c['public_sample'],c['operations'],model,plan_repairs_used=c['selected_attempt'],tokenizer=tokenizer,
                                variant=proposal.get('qa_variant','r2_policy_context'))
            used+=result['new_model_calls']
            require(used<=9 and (not result['qa_generation_trace'] or result['qa_generation_trace'][0]['messages']==c['expected_messages']),'New QA scope/message differs')
        else:
            result={'id':c['id'],'status':c['old_status'],'answer':c['old_answer'],'failure':c['old_failure'],
                    'new_model_calls':0,'new_teacher_calls':0,'training_approved':False}
            if c['action']=='reuse_qa':result['reused_qa_messages_hash']=digest(c['expected_messages'])
        result.update(action=c['action'],upstream_record_hash=c['upstream_record_hash'],synthetic=synthetic)
        save(output/f'{i:02d}.json',result)
        if not synthetic:save(root/'queue-status.json',{'phase':'fixed_context_qa','records':i+1,'new_qa_calls':used,'time':time.time()})


def verify(root,tokenizer,synthetic=False):
    _,proposal,cases=common(root)
    from tableqa.fixed_context_qa import run_fixed_qa
    from tableqa.models import ReplayModel,first_object_end
    from tableqa.data import digest
    output=root/('cpu-smoke' if synthetic else 'results')
    class Recorded(ReplayModel):
        def __init__(self,entries):self.entries=list(entries);self.used=0
        def generate(self,messages):
            require(self.used<len(self.entries),'Unexpected QA replay call');e=self.entries[self.used];self.used+=1
            require(messages==e['messages'] and e['response'] is not None,'QA replay message/backend failure')
            return deepcopy(e['response'])
    rows=[];total=0
    for i,c in enumerate(cases):
        r=load(output/f'{i:02d}.json');rows.append(r)
        require(r['id']==c['id'] and r['action']==c['action'] and r['upstream_record_hash']==c['upstream_record_hash'],'QA coverage/source differs')
        if c['action']!='new_qa':
            require(r['new_model_calls']==r['new_teacher_calls']==0 and r['answer']==c['old_answer'] and r['status']==c['old_status'],'Reused/failure record changed')
            continue
        entries=r['qa_generation_trace']
        for e in entries:
            response=e['response'];require(response is not None,'Unresolved backend failure')
            ids=tokenizer.apply_chat_template(e['messages'],tokenize=True,add_generation_prompt=True)
            require(ids==response['input_token_ids'] and len(ids)<=3584,'QA input token audit differs')
            tokens=response['output_token_ids'];require(len(tokens)<=512,'QA output budget exceeded')
            require(response['input_tokens']==len(ids) and response['output_tokens']==len(tokens),'QA counts differ')
            raw=tokenizer.decode(tokens,skip_special_tokens=True);end=first_object_end(raw)
            require(raw==response['raw_text'] and response['text']==(raw[:end] if end is not None else raw),'QA decoding differs')
        backend=Recorded(entries)
        fresh=run_fixed_qa(c['public_sample'],c['operations'],backend,plan_repairs_used=c['selected_attempt'],tokenizer=tokenizer,
                           variant=proposal.get('qa_variant','r2_policy_context'))
        for key in ['status','answer','failure','operations','execution_trace','qa_generation_trace','qa_budget_checks',
                    'plan_repairs_reused','new_repairs','new_model_calls','new_input_tokens','new_output_tokens','method']:
            require(fresh[key]==r[key],'QA deterministic replay differs: '+key)
        require(backend.used==len(entries)<=c['max_new_qa_calls'],'QA shared budget differs');total+=len(entries)
    require(total<=9,'Fixed QA batch budget exceeded')
    report={'questions':20,'new_qa_cases':5,'reused_qa':13,'plan_failures_preserved':2,
            'qa_calls':total,'complete_replay':True,'proposal_hash':proposal['proposal_hash'],
            'record_hashes':[digest(r) for r in rows],'new_real_model_calls':0 if synthetic else total,
            'scope':'CPU synthetic QA preview' if synthetic else proposal['interpretation'],'accuracy_improvement_proven':False}
    save(root/('cpu-smoke/verification.json' if synthetic else 'independent-replay.json'),report)
    print(json.dumps({k:v for k,v in report.items() if k!='record_hashes'}))


def run(root):
    approval=load(root/'authorization.json')
    require(approval.get('approved') is True and isinstance(approval.get('input_manifest_hash'),str),'Bound new QA authorization required')
    api,proposal,_=common(root,approval['input_manifest_hash'])
    require(approval.get('proposal_hash')==proposal['proposal_hash'],'Wrong new QA scope')
    require(not (root/'results').exists(),'Do not restart QA experiment')
    require(not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),'GPU busy')
    save(root/'model-identity.json',qa_identity(root,proposal));tokenizer=preflight(root)
    from tableqa.models import LocalModel
    model=api['TokenAuditedModel'](LocalModel(proposal['qa_base'],adapter=proposal['qa_adapter'],
        max_new_tokens=512,max_input_tokens=3584,device_map={'':0},seed=42))
    generate(root,model,tokenizer)


def smoke(root,cache):
    tokenizer=preflight(root,cache)
    from tableqa.models import ReplayModel
    class Synthetic(ReplayModel):
        def generate(self,messages):
            r=super().generate(messages);text=r['text']
            inputs=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
            outputs=tokenizer.encode(text,add_special_tokens=False)
            return {**r,'backend':'CPU-fixed-QA-fixture','raw_text':text,'input_token_ids':inputs,
                    'output_token_ids':outputs,'input_tokens':len(inputs),'output_tokens':len(outputs)}
    generate(root,Synthetic([{'answer':'Synthetic QA fixture only.'}]*5),tokenizer,synthetic=True)
    verify(root,tokenizer,synthetic=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['freeze','run','verify','smoke'])
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--workspace',type=Path,default=Path('.'))
    parser.add_argument('--tokenizer-cache',type=Path)
    parser.add_argument('--qa-variant',choices=['r2_policy_context','r2_scope_contract'],default='r2_policy_context',
                        help='freeze only; run reads the bound proposal')
    args=parser.parse_args();root=args.root.resolve()
    if args.stage=='freeze':freeze(args.workspace.resolve(),root,args.qa_variant)
    elif args.stage=='run':run(root)
    elif args.stage=='smoke':
        require(args.tokenizer_cache is not None,'CPU QA smoke requires tokenizer cache');smoke(root,args.tokenizer_cache.resolve())
    else:
        verify(root,preflight(root));save(root/'queue-status.json',{'phase':'fixed_context_qa_replay_verified','time':time.time()})
