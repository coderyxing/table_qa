"""同20题训练侧配对方案。freeze/smoke无模型；run需新的绑定授权。"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import time

ARMS=('component','row_structure')


def load(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');temporary.replace(path)


def require(condition,message):
    if not condition:raise ValueError(message)


def freeze(workspace,root):
    from transformers import AutoTokenizer
    from tableqa.data import digest
    from tableqa.inference import public
    from tableqa.component_messages import plan_messages as control_messages,method_spec as control_spec,dump
    from tableqa.row_structure import plan_messages as row_messages,method_spec as row_spec
    from tableqa.component_feedback import VERSION,CODES
    old=workspace/'runs/component-train-pilot-execution-20261119/final-verified'
    samples=load(old/'public-samples.json');previous=load(old/'proposal.json')
    require(len(samples)==20 and digest(samples)==previous['samples_hash'],'Original20sample binding changed')
    source=workspace/'runs/accuracy-qa-scale-4096-20261115/final-verified/fetaqa/source-samples.jsonl'
    require(sha(source)==previous['source_sha256'],'Training source changed')
    original={s['id']:s for s in [json.loads(l) for l in source.read_text(encoding='utf-8').splitlines()]}
    for row in samples:
        sample=original[row['public_sample']['id']]
        require(sample['split']=='train' and digest(sample)==row['source_sample_hash'] and public(sample)==row['public_sample'],
                'Pair sample is not bound to original public train source')
    require(not root.exists(),'Preserve existing pair freeze')
    cache=workspace/'runs/hitab-extension-20261117/teacher-tokenizer'
    verification=load(cache/'verification.json')
    for name,item in verification['files'].items():require(sha(cache/name)==item['sha256'],'Tokenizer changed')
    tokenizer=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    count=lambda m:len(tokenizer.apply_chat_template(m,tokenize=True,add_generation_prompt=True))
    expected={arm:[] for arm in ARMS}
    for row in samples:
        sample=row['public_sample']
        for arm in ARMS:
            messages=control_messages(sample) if arm=='component' else row_messages(sample)[0]
            initial=count(messages);payload=json.loads(messages[1]['content']);lengths=[]
            for code in CODES:
                payload['repair_feedback']={'code':code,'step':7}
                lengths.append(count([messages[0],{'role':'user','content':dump(payload)}]))
            require(max([initial,*lengths])<=3584,'Frozen pair input exceeds budget')
            expected[arm].append({'id':sample['id'],'messages':messages,'initial_tokens':initial,'maximum_repair_tokens':max(lengths)})
    proposal={k:previous[k] for k in ['teacher','qa_base','qa_adapter','qa_adapter_identity','source_sha256']}
    proposal.update(scope='same20train paired feasibility; no accuracy/causal generalization claim',
        samples_hash=digest(samples),n=20,arms=list(ARMS),arm_methods={'component':control_spec(),'row_structure':row_spec()},
        feedback_version=VERSION,controls_shared=['source','current executor','feedback','QA prompt','weights','decode','budgets'],
        order='component first for even question indices; row_structure first for odd',
        max_generation_calls=120,max_repairs_per_question_per_arm=1,warmup_calls=0,
        input_budget=3584,generation_budget=512,seed=42,precision='BF16',decode='greedy',
        new_training=False,execution_approved=False,automatic_expansion=False,
        forbidden=['dev','confirmation','test','training','reference-based online routing'],
        expected_messages_hash=digest(expected))
    proposal['proposal_hash']=digest(proposal)
    root.mkdir(parents=True)
    for path in sorted((workspace/'tableqa').glob('*.py')):
        target=root/'source/tableqa'/path.name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
    shutil.copyfile(__file__,root/'runner.py')
    shutil.copyfile(workspace/'scripts/run_component_train_pilot.py',root/'pilot_common.py')
    for role in ['teacher','qa']:
        shutil.copyfile(workspace/f'runs/hitab-extension-20261117/{role}-tokenizer/official-metadata.json',root/f'{role}-metadata.json')
    save(root/'proposal.json',proposal);save(root/'public-samples.json',samples);save(root/'expected-messages.json',expected)
    manifest={p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
    save(root/'input-manifest.json',manifest)
    save(root/'freeze.json',{'proposal_hash':proposal['proposal_hash'],'input_manifest_hash':digest(manifest),
                           'files':len(manifest),'execution_approved':False,'new_model_calls':0})
    print(json.dumps(load(root/'freeze.json')))


def common(root,approved_manifest=None):
    # 在执行共享helper前先验证文件；不从工作树导入同名实验代码。
    manifest=load(root/'input-manifest.json')
    identity=hashlib.sha256(json.dumps(manifest,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    require(identity==load(root/'freeze.json')['input_manifest_hash'],'Manifest changed')
    if approved_manifest is not None:require(identity==approved_manifest,'Authorized pair bundle changed')
    for name,expected in manifest.items():
        path=(root/name).resolve();require(path.is_relative_to(root) and sha(path)==expected,'Frozen file changed: '+name)
    api=runpy.run_path(str(root/'pilot_common.py'));proposal,samples=api['bootstrap'](root)
    from tableqa.data import digest
    unsigned=dict(proposal);expected=unsigned.pop('proposal_hash')
    require(digest(unsigned)==expected,'Proposal identity changed')
    require(proposal['arms']==list(ARMS) and proposal['n']==20 and proposal['max_generation_calls']==120,'Wrong pair scope')
    expected=load(root/'expected-messages.json')
    require(digest(expected)==proposal['expected_messages_hash'],'Expected message identity changed')
    return api,proposal,samples


def generate(root,teacher,qa,tokenizers=None,synthetic=False):
    api,proposal,samples=common(root)
    from tableqa.component_runtime import predict_component_candidate
    expected={arm:{r['id']:r['messages'] for r in load(root/'expected-messages.json')[arm]} for arm in ARMS}
    output=root/('cpu-smoke' if synthetic else 'results')
    require(not (output/'component').exists(),'Preserve existing pair generation records')
    for i,row in enumerate(samples):
        for arm in (ARMS if i%2==0 else ARMS[::-1]):
            record=predict_component_candidate(row['public_sample'],teacher,qa,tokenizers=tokenizers,plan_variant=arm)
            require(record['generation_trace'] and record['generation_trace'][0]['messages']==expected[arm][record['id']],
                    'Initial input differs from frozen pair')
            record['arm']=arm;record['original_train_source_hash']=row['source_sample_hash']
            save(output/arm/f'{i:02d}.json',record)
            if not synthetic:
                save(root/'queue-status.json',{'phase':'generating_paired_train_pilot','completed_records':i*2+1+(arm==(ARMS if i%2==0 else ARMS[::-1])[-1]),'time':time.time()})


def preflight(root,caches=None):
    """真实模型加载前，用本机实际tokenizer重建两组输入，不生成任何token。"""
    _,proposal,samples=common(root)
    from transformers import AutoTokenizer
    from tableqa.component_messages import plan_messages as control_messages,dump
    from tableqa.row_structure import plan_messages as row_messages
    from tableqa.component_feedback import CODES
    expected=load(root/'expected-messages.json')
    tokenizer=AutoTokenizer.from_pretrained(str(caches['plan'] if caches else proposal['teacher']),
                                            local_files_only=True,trust_remote_code=False)
    checks=[]
    for arm in ARMS:
        for source,frozen in zip(samples,expected[arm]):
            sample=source['public_sample']
            messages=control_messages(sample) if arm=='component' else row_messages(sample)[0]
            require(messages==frozen['messages'] and sample['id']==frozen['id'],'Actual server messages differ')
            count=lambda m:len(tokenizer.apply_chat_template(m,tokenize=True,add_generation_prompt=True))
            initial=count(messages);payload=json.loads(messages[1]['content']);repairs=[]
            for code in CODES:
                payload['repair_feedback']={'code':code,'step':7}
                repairs.append(count([messages[0],{'role':'user','content':dump(payload)}]))
            require(initial==frozen['initial_tokens'] and max(repairs)==frozen['maximum_repair_tokens']<=3584,
                    'Actual tokenizer budget differs from frozen pair')
            checks.append({'arm':arm,'id':sample['id'],'initial_tokens':initial,'maximum_repair_tokens':max(repairs)})
    return {'records':40,'checks':checks,'new_model_calls':0,'all_initial_messages_exact':True}


def verify(root,tokenizers,synthetic=False):
    api,proposal,samples=common(root);output=root/('cpu-smoke' if synthetic else 'results');reports={}
    from tableqa.data import digest
    record_hashes={}
    for arm in ARMS:
        records=[load(output/arm/f'{i:02d}.json') for i in range(20)]
        require(all(r['arm']==r['plan_variant']==arm and r['method']==proposal['arm_methods'][arm]
                    and r['feedback_version']==proposal['feedback_version'] for r in records),'Arm/configuration changed')
        reports[arm]=api['verify_records'](root,records,tokenizers,plan_variant=arm)
        record_hashes[arm]=[digest(record) for record in records]
    total=sum(r['generation_calls'] for r in reports.values());require(total<=120,'Pair total exceeds scope')
    report={'arms':reports,'records':40,'proposal_hash':proposal['proposal_hash'],'record_hashes':record_hashes,
            'generation_calls':total,'new_real_model_calls':0 if synthetic else total,
            'scope':'CPU synthetic replay only' if synthetic else 'paired train feasibility only',
            'accuracy_improvement_proven':False,'semantic_review':'pending','training_approved':False}
    save(root/('cpu-smoke/verification.json' if synthetic else 'independent-replay.json'),report)
    print(json.dumps(report))


def run(root):
    approval=load(root/'authorization.json')
    require(approval.get('approved') is True and isinstance(approval.get('input_manifest_hash'),str),'No bound pair authorization')
    api,proposal,_=common(root,approval['input_manifest_hash'])
    require(approval.get('proposal_hash')==proposal['proposal_hash'],'Wrong authorized pair scope')
    require(not (root/'results').exists(),'Do not restart previous pair results')
    require(not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip(),'GPU busy')
    save(root/'queue-status.json',{'phase':'verifying_pair_model_identity','time':time.time()})
    save(root/'model-identity.json',api['model_identity'](root,proposal))
    save(root/'runtime-preflight.json',preflight(root))
    from tableqa.models import LocalModel
    teacher=api['TokenAuditedModel'](LocalModel(proposal['teacher'],max_new_tokens=512,max_input_tokens=3584,device_map='balanced',seed=42))
    qa=api['TokenAuditedModel'](LocalModel(proposal['qa_base'],adapter=proposal['qa_adapter'],max_new_tokens=512,max_input_tokens=3584,device_map={'':0},seed=42))
    generate(root,teacher,qa)
    save(root/'queue-status.json',{'phase':'pair_generation_complete_pending_replay','time':time.time()})


def smoke(root,cache):
    common(root)
    from transformers import AutoTokenizer
    from tableqa.models import ReplayModel
    tokenizer=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    save(root/'cpu-smoke/preflight.json',preflight(root,{'plan':cache,'qa':cache}))
    class Synthetic(ReplayModel):
        def generate(self,messages):
            phase=json.loads(messages[1]['content'])['phase']
            text=json.dumps({'operations':[{'op':'Generate_key_rows_abstract'}]} if phase=='plan' else {'answer':'Synthetic pair replay only.'})
            ids=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True);output=tokenizer.encode(text,add_special_tokens=False)
            return {'text':text,'raw_text':text,'input_token_ids':ids,'output_token_ids':output,
                    'input_tokens':len(ids),'output_tokens':len(output),'backend':'cpu-synthetic-not-LLM','cache_hit':False}
    generate(root,Synthetic([]),Synthetic([]),{'plan':tokenizer,'qa':tokenizer},synthetic=True)
    verify(root,{'plan':tokenizer,'qa':tokenizer},synthetic=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('stage',choices=['freeze','run','verify','smoke'])
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--workspace',type=Path,default=Path('.'));parser.add_argument('--tokenizer-cache',type=Path)
    args=parser.parse_args();root=args.root.resolve()
    if args.stage=='freeze':freeze(args.workspace.resolve(),root)
    elif args.stage=='run':run(root)
    elif args.stage=='smoke':
        require(args.tokenizer_cache is not None,'CPU smoke needs tokenizer cache');smoke(root,args.tokenizer_cache.resolve())
    else:
        _,proposal,_=common(root)
        from transformers import AutoTokenizer
        tokenizers={phase:AutoTokenizer.from_pretrained(proposal[name],local_files_only=True,trust_remote_code=False) for phase,name in [('plan','teacher'),('qa','qa_base')]}
        verify(root,tokenizers)
        save(root/'queue-status.json',{'phase':'paired_pilot_replay_verified_semantics_pending','time':time.time()})
