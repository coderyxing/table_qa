"""完整R2恢复接口的20题独立验证。freeze/smoke无模型，run须新范围授权。"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import time

VARIANT='r2_compatible'


def message_api(variant):
    """显式选择已实现接口；不能由包内字符串导入任意模块。"""
    if variant=='r2_compatible':
        from tableqa import r2_messages
        return r2_messages
    if variant=='r2_mixed':
        from tableqa import r2_mixed_messages
        return r2_mixed_messages
    raise ValueError('Unknown frozen R2 pilot variant')


def load(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');temporary.replace(path)


def require(condition,message):
    if not condition:raise ValueError(message)


def freeze(workspace,root,variant=VARIANT):
    from transformers import AutoTokenizer
    from tableqa.data import digest
    from tableqa.inference import public
    from tableqa.r2_messages import method_spec as baseline_method
    selected=message_api(variant)
    plan_messages,qa_messages,method_spec=selected.plan_messages,selected.qa_messages,selected.method_spec
    from tableqa.component_feedback import CODES,VERSION
    from tableqa.component_messages import dump
    old=workspace/'runs/row-structure-pair-execution-20261119/final-verified'
    samples=load(old/'public-samples.json');previous=load(old/'proposal.json')
    require(len(samples)==20 and digest(samples)==previous['samples_hash'],'Exact same20public samples required')
    source=workspace/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    require(sha(source)==previous['source_sha256'],'Training source changed')
    original={s['id']:s for s in [json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]}
    for row in samples:
        s=original[row['public_sample']['id']]
        require(s['split']=='train' and digest(s)==row['source_sample_hash'] and public(s)==row['public_sample'],
                'Public train source binding changed')
    budget=load(workspace/'runs/r2-runtime-budget-20261119/verification.json')
    require(budget['method']==baseline_method() and budget['full_table_qa_training_messages_exact']==4096,
            'Restored message/training alignment prerequisite changed')
    probes=[[{'op':'Generate_key_rows_abstract'}] for _ in samples]
    baseline_binding=None
    if variant=='r2_mixed':
        evidence=load(workspace/'runs/mixed-component-cpu-20261119/verification.json')
        require(evidence['method']==method_spec() and evidence['original_qa_messages_exact']==20,
                'Mixed CPU prerequisite changed')
        require([c['id'] for c in evidence['cases']]==[s['public_sample']['id'] for s in samples],
                'Synthetic probe coverage differs')
        probes=[c.get('probe_plan',probes[i]) for i,c in enumerate(evidence['cases'])]
        base=workspace/'runs/r2-restored-train-execution-20261119/final-verified'
        base_report=load(base/'independent-replay.json')
        require(base_report['complete_replay'] and base_report['questions']==20,'Baseline not verified')
        require(load(base/'public-samples.json')==samples,'Baseline comparison sources differ')
        base_manifest=load(base/'input-manifest.json')
        require(digest(base_manifest)==load(base/'freeze.json')['input_manifest_hash'],'Baseline manifest changed')
        for name,expected in base_manifest.items():require(sha(base/name)==expected,'Baseline frozen input changed')
        require(load(base/'proposal.json')['method']==baseline_method(),'Baseline method differs')
        require([digest(load(base/'results'/f'{i:02d}.json')) for i in range(20)]==base_report['record_hashes'],
                'Baseline result binding changed')
        baseline_binding={'proposal_hash':load(base/'proposal.json')['proposal_hash'],
                          'replay_sha256':sha(base/'independent-replay.json'),
                          'record_hashes':base_report['record_hashes'],
                          'interpretation':'same20train descriptive comparison; reused baseline cost, no isolated timing claim'}
    require(not root.exists(),'Preserve existing restored-R2 freeze')
    tokenizers={}
    for phase,role in [('plan','teacher'),('qa','qa')]:
        cache=workspace/f'runs/hitab-extension-20261117/{role}-tokenizer';verified=load(cache/'verification.json')
        for name,item in verified['files'].items():require(sha(cache/name)==item['sha256'],'Tokenizer changed')
        tokenizers[phase]=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    count=lambda m,phase:len(tokenizers[phase].apply_chat_template(m,tokenize=True,add_generation_prompt=True))
    expected=[]
    for row in samples:
        sample=row['public_sample'];messages=plan_messages(sample);payload=json.loads(messages[1]['content']);lengths=[]
        for code in CODES:
            payload['repair_feedback']={'code':code,'step':7}
            lengths.append(count([messages[0],{'role':'user','content':dump(payload)}],'plan'))
        qa,_=qa_messages(sample,[{'op':'Generate_key_rows_abstract'}])
        initial=count(messages,'plan');qa_count=count(qa,'qa')
        require(max(initial,*lengths,qa_count)<=3584,'Fixed20source exceeds preflight budget')
        expected.append({'id':sample['id'],'plan_messages':messages,'plan_tokens':initial,
                         'plan_repair_max':max(lengths),'full_table_qa_messages':qa,'full_table_qa_tokens':qa_count})
    proposal={k:previous[k] for k in ['teacher','qa_base','qa_adapter','qa_adapter_identity','source_sha256']}
    proposal.update(scope='same20train '+variant+' feasibility only; not accuracy confirmation',
        plan_variant=variant,method=method_spec(),feedback_version=VERSION,n=20,samples_hash=digest(samples),
        synthetic_probe_hash=digest(probes),comparison_baseline=baseline_binding,
        expected_messages_hash=digest(expected),max_generation_calls=60,max_repairs_per_question_shared=1,
        max_operations=8,input_budget=3584,generation_budget=512,seed=42,precision='BF16',decode='greedy',
        warmup_calls=0,new_training=False,execution_approved=False,automatic_expansion=False,
        forbidden=['dev','confirmation','test','training','reference-based online routing'],
        interpretation='train feasibility; model must select operations and parameters; not accuracy confirmation')
    proposal['proposal_hash']=digest(proposal);root.mkdir(parents=True)
    for path in sorted((workspace/'tableqa').glob('*.py')):
        target=root/'source/tableqa'/path.name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
    shutil.copyfile(__file__,root/'runner.py');shutil.copyfile(workspace/'scripts/run_component_train_pilot.py',root/'pilot_common.py')
    for role in ['teacher','qa']:
        shutil.copyfile(workspace/f'runs/hitab-extension-20261117/{role}-tokenizer/official-metadata.json',root/f'{role}-metadata.json')
    save(root/'proposal.json',proposal);save(root/'public-samples.json',samples);save(root/'expected-messages.json',expected)
    save(root/'synthetic-probes.json',probes)
    manifest={p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
    save(root/'input-manifest.json',manifest);save(root/'freeze.json',{'proposal_hash':proposal['proposal_hash'],
        'input_manifest_hash':digest(manifest),'files':len(manifest),'execution_approved':False,'new_real_model_calls':0})
    print(json.dumps(load(root/'freeze.json')))


def common(root,approved_manifest=None):
    manifest=load(root/'input-manifest.json')
    actual=hashlib.sha256(json.dumps(manifest,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    require(actual==load(root/'freeze.json')['input_manifest_hash'],'Manifest changed')
    if approved_manifest is not None:require(actual==approved_manifest,'Authorized source bundle changed')
    for name,expected in manifest.items():
        path=(root/name).resolve();require(path.is_relative_to(root) and sha(path)==expected,'Frozen file changed: '+name)
    api=runpy.run_path(str(root/'pilot_common.py'));proposal,samples=api['bootstrap'](root)
    from tableqa.data import digest
    selected=message_api(proposal['plan_variant'])
    from tableqa.component_feedback import VERSION
    unsigned=dict(proposal);expected=unsigned.pop('proposal_hash');require(digest(unsigned)==expected,'Proposal identity changed')
    require(proposal['method']==selected.method_spec() and proposal['feedback_version']==VERSION,
            'Restored R2 configuration changed')
    require(proposal['n']==20 and proposal['max_generation_calls']==60 and not proposal['new_training'],'Wrong trial scope')
    require(digest(load(root/'expected-messages.json'))==proposal['expected_messages_hash'],'Expected message identity changed')
    require(digest(load(root/'synthetic-probes.json'))==proposal['synthetic_probe_hash'],'Synthetic probes changed')
    return api,proposal,samples


def preflight(root,caches=None):
    _,proposal,samples=common(root)
    from transformers import AutoTokenizer
    selected=message_api(proposal['plan_variant'])
    plan_messages,qa_messages=selected.plan_messages,selected.qa_messages
    from tableqa.component_feedback import CODES
    from tableqa.component_messages import dump
    expected=load(root/'expected-messages.json')
    tokenizers={phase:AutoTokenizer.from_pretrained(str(caches[phase] if caches else proposal[name]),local_files_only=True,
                trust_remote_code=False) for phase,name in [('plan','teacher'),('qa','qa_base')]}
    count=lambda m,phase:len(tokenizers[phase].apply_chat_template(m,tokenize=True,add_generation_prompt=True))
    for row,frozen in zip(samples,expected):
        sample=row['public_sample'];messages=plan_messages(sample);qa,_=qa_messages(sample,[{'op':'Generate_key_rows_abstract'}])
        require(messages==frozen['plan_messages'] and qa==frozen['full_table_qa_messages'],'Runtime messages differ')
        require(count(messages,'plan')==frozen['plan_tokens'] and count(qa,'qa')==frozen['full_table_qa_tokens'],'Runtime tokenizer differs')
        payload=json.loads(messages[1]['content']);lengths=[]
        for code in CODES:
            payload['repair_feedback']={'code':code,'step':7}
            lengths.append(count([messages[0],{'role':'user','content':dump(payload)}],'plan'))
        require(max(lengths)==frozen['plan_repair_max']<=3584,'Runtime repair budget differs')
    return {'questions':20,'plan_messages_exact':20,'full_table_qa_fixture_messages_exact':20,'repair_variants_checked':240,'new_model_calls':0},tokenizers


def generate(root,teacher,qa,tokenizers=None,synthetic=False):
    _,proposal,samples=common(root)
    from tableqa.component_runtime import predict_component_candidate
    expected=load(root/'expected-messages.json');output=root/('cpu-smoke' if synthetic else 'results')
    require(not (output/'00.json').exists(),'Do not restart existing generation records')
    for i,(row,frozen) in enumerate(zip(samples,expected)):
        record=predict_component_candidate(row['public_sample'],teacher,qa,tokenizers=tokenizers,plan_variant=proposal['plan_variant'])
        require(record['generation_trace'] and record['generation_trace'][0]['messages']==frozen['plan_messages'],'Actual initial message changed')
        record['original_train_source_hash']=row['source_sample_hash'];save(output/f'{i:02d}.json',record)
        if not synthetic:save(root/'queue-status.json',{'phase':'generating_'+proposal['plan_variant']+'_train_pilot','completed':i+1,'time':time.time()})


def verify(root,tokenizers,synthetic=False):
    api,proposal,_=common(root);output=root/('cpu-smoke' if synthetic else 'results')
    from tableqa.data import digest
    records=[load(output/f'{i:02d}.json') for i in range(20)]
    require(all(r['plan_variant']==proposal['plan_variant'] and r['method']==proposal['method'] and r['feedback_version']==proposal['feedback_version']
                for r in records),'Mixed restored-R2 configuration')
    report=api['verify_records'](root,records,tokenizers,plan_variant=proposal['plan_variant'])
    report.update(proposal_hash=proposal['proposal_hash'],record_hashes=[digest(r) for r in records],
                  scope='CPU synthetic replay only' if synthetic else 'restored R2 train feasibility only',new_real_model_calls=0 if synthetic else report['generation_calls'])
    save(root/('cpu-smoke/verification.json' if synthetic else 'independent-replay.json'),report)
    print(json.dumps({k:v for k,v in report.items() if k!='record_hashes'}))


def run(root):
    approval=load(root/'authorization.json')
    require(approval.get('approved') is True and isinstance(approval.get('input_manifest_hash'),str),'No bound restored-R2 authorization')
    api,proposal,_=common(root,approval['input_manifest_hash'])
    require(approval.get('proposal_hash')==proposal['proposal_hash'],'Wrong authorized restored-R2 scope')
    require(not (root/'results').exists(),'Do not restart previous results')
    require(not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),'GPU busy')
    save(root/'queue-status.json',{'phase':'verifying_'+proposal['plan_variant']+'_model_identity','time':time.time()})
    save(root/'model-identity.json',api['model_identity'](root,proposal));checked,_=preflight(root);save(root/'runtime-preflight.json',checked)
    from tableqa.models import LocalModel
    teacher=api['TokenAuditedModel'](LocalModel(proposal['teacher'],max_new_tokens=512,max_input_tokens=3584,device_map='balanced',seed=42))
    qa=api['TokenAuditedModel'](LocalModel(proposal['qa_base'],adapter=proposal['qa_adapter'],max_new_tokens=512,max_input_tokens=3584,device_map={'':0},seed=42))
    generate(root,teacher,qa)
    save(root/'queue-status.json',{'phase':'generation_complete_pending_replay','time':time.time()})


def smoke(root,cache):
    common(root);checked,tokenizers=preflight(root,{'plan':cache,'qa':cache})
    from tableqa.models import ReplayModel
    class Synthetic(ReplayModel):
        def __init__(self,values,tokenizer):super().__init__(values);self.tokenizer=tokenizer
        def generate(self,messages):
            response=super().generate(messages);text=response['text']
            ids=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True);output=self.tokenizer.encode(text,add_special_tokens=False)
            return {**response,'raw_text':text,'input_token_ids':ids,'output_token_ids':output,'input_tokens':len(ids),
                    'output_tokens':len(output),'backend':'CPU-synthetic-not-LLM'}
    save(root/'cpu-smoke/preflight.json',checked)
    generate(root,Synthetic([{'operations':plan} for plan in load(root/'synthetic-probes.json')],tokenizers['plan']),
             Synthetic([{'answer':'CPU restored-R2 fixture only.'}]*20,tokenizers['qa']),tokenizers,synthetic=True)
    verify(root,tokenizers,synthetic=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['freeze','run','verify','smoke'])
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--workspace',type=Path,default=Path('.'));parser.add_argument('--tokenizer-cache',type=Path)
    parser.add_argument('--variant',choices=['r2_compatible','r2_mixed'],default=VARIANT,help='freeze only; run identity is bound by proposal')
    args=parser.parse_args();root=args.root.resolve()
    if args.stage=='freeze':freeze(args.workspace.resolve(),root,args.variant)
    elif args.stage=='run':run(root)
    elif args.stage=='smoke':
        require(args.tokenizer_cache is not None,'CPU smoke needs cache');smoke(root,args.tokenizer_cache.resolve())
    else:
        _,tokenizers=preflight(root);verify(root,tokenizers)
        save(root/'queue-status.json',{'phase':load(root/'proposal.json')['plan_variant']+'_pilot_replay_verified_semantics_pending','time':time.time()})
