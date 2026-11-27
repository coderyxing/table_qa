"""独立20题train试跑入口：freeze不加载模型；run需要绑定范围的授权记录。"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time


def load(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def sha(path):
    value=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024*1024),b''):value.update(chunk)
    return value.hexdigest()


def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    temporary.replace(path)


def require(condition,message):
    if not condition:raise ValueError(message)


def freeze(workspace,root):
    """复制独立源码与官方文件身份，不写旧运行目录，不创建授权记录。"""
    from tableqa.data import digest
    from tableqa.component_messages import method_spec
    proposal_dir=workspace/'runs/component-train-pilot-proposal-20261119'
    proposal=load(proposal_dir/'proposal.json');public=load(proposal_dir/'public-samples.json')
    identity=dict(proposal);expected=identity.pop('proposal_hash')
    require(digest(identity)==expected,'Proposal hash mismatch')
    require(proposal['method']==method_spec() and digest(public)==proposal['samples_hash'],'Scope changed')
    require(len(public)==20 and len({r['table_hash'] for r in public})==20,'Need20 tables/questions')
    for name,expected in proposal['source_hashes'].items():require(sha(workspace/name)==expected,'Source changed: '+name)
    require(not root.exists(),'Preserve existing pilot freeze directory')
    root.mkdir(parents=True)
    for path in sorted((workspace/'tableqa').glob('*.py')):
        target=root/'source/tableqa'/path.name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
    shutil.copyfile(Path(__file__),root/'runner.py')
    save(root/'proposal.json',proposal);save(root/'public-samples.json',public)
    for role in ['teacher','qa']:
        shutil.copyfile(workspace/f'runs/hitab-extension-20261117/{role}-tokenizer/official-metadata.json',root/f'{role}-metadata.json')
    manifest={p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
    save(root/'input-manifest.json',manifest)
    save(root/'freeze.json',{'proposal_hash':proposal['proposal_hash'],'input_manifest_hash':digest(manifest),
        'files':len(manifest),'execution_approved':False,'new_model_calls':0})
    print(json.dumps(load(root/'freeze.json')))


def bootstrap(root,expected_manifest=None):
    """必须在独立进程中从冻结包导入；拒绝错误工作树提供的同名模块。"""
    # 先用标准库验字节，再导入冻结源码，避免校验前执行被改过的__init__。
    manifest=load(root/'input-manifest.json')
    actual=hashlib.sha256(json.dumps(manifest,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    require(actual==load(root/'freeze.json')['input_manifest_hash'],'Manifest identity changed')
    if expected_manifest is not None:require(actual==expected_manifest,'Authorized frozen bundle changed')
    for name,expected in manifest.items():
        path=(root/name).resolve()
        require(path.is_relative_to(root) and sha(path)==expected,'Frozen file mismatch: '+name)
    sys.path.insert(0,str(root/'source'))
    import tableqa
    require(Path(tableqa.__file__).resolve().parent==root/'source/tableqa','Wrong source library imported')
    from tableqa.data import digest
    proposal=load(root/'proposal.json');samples=load(root/'public-samples.json')
    require(digest(samples)==proposal['samples_hash'],'Sample identity changed')
    return proposal,samples


def model_identity(root,proposal):
    """核对实际19个权重分片及运行文件；路径一致不能代替权重一致。"""
    from tableqa.data import digest
    identities={}
    for role,revision,location in [('teacher','5ede1c97bbab6ce5cda5812749b4c0bdf79b18dd',proposal['teacher']),
                                   ('qa','aa8e72537993ba99e69dfaafa59ed015b17504d1',proposal['qa_base'])]:
        metadata=load(root/f'{role}-metadata.json');require(metadata['sha']==revision,'Official revision changed')
        indexed={e['rfilename']:e for e in metadata['siblings']}
        names=['config.json','generation_config.json','model.safetensors.index.json','tokenizer.json','tokenizer_config.json','vocab.json','merges.txt']
        names+=sorted(n for n in indexed if n.startswith('model-') and n.endswith('.safetensors'))
        identities[role]={}
        for name in names:
            entry=indexed[name];path=Path(location)/name
            require(path.stat().st_size==entry['size'],'File size mismatch: '+str(path))
            actual=sha(path)
            if entry.get('lfs'):require(actual==entry['lfs']['sha256'],'Weight SHA mismatch: '+name)
            else:
                raw=path.read_bytes();blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
                require(blob==entry['blobId'],'Git blob mismatch: '+name)
            identities[role][name]=actual
    adapter={n:sha(Path(proposal['qa_adapter'])/n) for n in ['adapter_config.json','adapter_model.safetensors']}
    require(digest(adapter)==proposal['qa_adapter_identity'],'Original QA adapter changed')
    return {**identities,'adapter':adapter,'adapter_identity':digest(adapter)}


class TokenAuditedModel:
    """原样返回模型结果；只抄录实际generate输入/输出张量，不改变生成参数。"""
    def __init__(self,backend):
        self.backend=backend;self.tokenizer=backend.tokenizer;self.max_new_tokens=backend.max_new_tokens
        self.captured=None;original=backend.model.generate
        def capture(*args,**kwargs):
            output=original(*args,**kwargs);prompt=kwargs['input_ids'];n=prompt.shape[-1]
            self.captured={'input_token_ids':prompt[0].detach().cpu().tolist(),
                           'output_token_ids':output[0,n:].detach().cpu().tolist()}
            return output
        backend.model.generate=capture

    def generate(self,messages):
        self.captured=None;response=self.backend.generate(messages)
        require(self.captured is not None,'Missing actual token tensor audit')
        require(len(self.captured['input_token_ids'])==response['input_tokens'] and
                len(self.captured['output_token_ids'])==response['output_tokens'],'Token count mismatch')
        return {**response,**self.captured}


def run(root):
    approval=load(root/'authorization.json')
    require(approval.get('approved') is True and isinstance(approval.get('input_manifest_hash'),str),
            'User authorization must bind the reviewed frozen source bundle')
    proposal,samples=bootstrap(root,expected_manifest=approval['input_manifest_hash'])
    require(approval.get('approved') is True and approval.get('proposal_hash')==proposal['proposal_hash'],
            'User authorization must bind this exact additional GPU scope')
    require(not (root/'results').exists(),'Existing generation results must not be restarted')
    # 读GPU现状，不结束其他进程，也不自动排队新变体。
    processes=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
    require(not processes,'GPU compute processes are already running')
    save(root/'queue-status.json',{'phase':'verifying_model_identity','time':time.time()})
    identity=model_identity(root,proposal);save(root/'model-identity.json',identity)
    from tableqa.models import LocalModel
    from tableqa.component_runtime import predict_component_candidate
    teacher=TokenAuditedModel(LocalModel(proposal['teacher'],max_new_tokens=512,max_input_tokens=3584,
                                        device_map='balanced',seed=42))
    qa=TokenAuditedModel(LocalModel(proposal['qa_base'],adapter=proposal['qa_adapter'],max_new_tokens=512,
                                   max_input_tokens=3584,device_map={'':0},seed=42))
    results=root/'results';results.mkdir()
    for i,row in enumerate(samples):
        save(root/'queue-status.json',{'phase':'generating_train_pilot','completed':i,'time':time.time()})
        record=predict_component_candidate(row['public_sample'],teacher,qa)
        record['original_train_source_hash']=row['source_sample_hash']
        save(results/f'{i:02d}.json',record)
    save(root/'queue-status.json',{'phase':'generation_complete_pending_cpu_replay','completed':20,'time':time.time()})


def verify_records(root,records,tokenizers,plan_variant='component'):
    """独立回放每次消息及计划；真实token ID与原始解码逐一核对。"""
    from tableqa.component_runtime import predict_component_candidate
    from tableqa.models import ReplayModel, first_object_end
    _,samples=bootstrap(root)
    require(len(records)==20,'Missing pilot records')
    total=0
    class Recorded(ReplayModel):
        def __init__(self,entries):self.entries=list(entries);self.used=0
        def generate(self,messages):
            require(self.used<len(self.entries),'Unexpected replay call')
            entry=self.entries[self.used];self.used+=1
            require(messages==entry['messages'],'Actual message replay differs')
            require(entry['response'] is not None,'Backend exception needs separate diagnosis; not silently skipped')
            return deepcopy(entry['response'])
    for row,record in zip(samples,records):
        require(record['id']==row['public_sample']['id'],'Question coverage differs')
        entries=record['generation_trace']
        for entry in entries:
            response=entry['response'];require(response is not None,'Unresolved backend failure')
            tokenizer=tokenizers[entry['phase']]
            ids=tokenizer.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)
            require(ids==response['input_token_ids'] and len(ids)<=3584,'Input token audit differs')
            output=response['output_token_ids'];require(len(output)<=512,'Output exceeds512')
            require(response['input_tokens']==len(ids) and response['output_tokens']==len(output),
                    'Recorded token counts differ from actual IDs')
            raw=tokenizer.decode(output,skip_special_tokens=True)
            require(raw==response['raw_text'],'Raw token decoding differs')
            end=first_object_end(raw)
            require(response['text']==(raw[:end] if end is not None else raw),'Processed response differs')
        teacher=Recorded([e for e in entries if e['phase']=='plan']);qa=Recorded([e for e in entries if e['phase']=='qa'])
        replay=predict_component_candidate(row['public_sample'],teacher,qa,tokenizers=tokenizers,plan_variant=plan_variant)
        for key in ['status','answer','failure','operations','execution_trace','budget_checks']:
            require(replay[key]==record[key],'Replay differs: '+key)
        for a,b in zip(entries,replay['generation_trace']):
            require(a['accepted']==b['accepted'] and a['error']==b['error'],'Validation verdict replay differs')
        for key in ['model_calls','repairs','phase_calls','input_tokens','output_tokens']:
            require(record['metrics'][key]==replay['metrics'][key],'Accounting replay differs: '+key)
        require(teacher.used+qa.used==len(entries),'Unconsumed backend records')
        require(record['metrics']['repairs']<=1 and len(entries)<=3,'Shared call budget violated')
        total+=len(entries)
    require(total<=60,'Pilot total call budget violated')
    return {'questions':20,'generation_calls':total,'complete_replay':True,'semantic_review':'pending',
            'accuracy_improvement_proven':False}


def verify(root):
    proposal,_=bootstrap(root)
    from transformers import AutoTokenizer
    tokenizers={phase:AutoTokenizer.from_pretrained(proposal[name],local_files_only=True,trust_remote_code=False)
                for phase,name in [('plan','teacher'),('qa','qa_base')]}
    records=[load(root/'results'/f'{i:02d}.json') for i in range(20)]
    report=verify_records(root,records,tokenizers)
    save(root/'independent-replay.json',report)
    save(root/'queue-status.json',{'phase':'pilot_replay_verified_semantics_pending','time':time.time()})


def smoke(root,tokenizer_cache):
    """仅在cpu-smoke子目录保存合成后端结果，不写真实results或授权文件。"""
    proposal,samples=bootstrap(root)
    from transformers import AutoTokenizer
    from tableqa.models import ReplayModel
    from tableqa.component_runtime import predict_component_candidate
    tokenizer=AutoTokenizer.from_pretrained(str(tokenizer_cache),local_files_only=True,trust_remote_code=False)
    class SyntheticBackend(ReplayModel):
        def generate(self,messages):
            response=super().generate(messages);text=response['text']
            input_ids=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
            output_ids=tokenizer.encode(text,add_special_tokens=False)
            return {**response,'raw_text':text,'input_token_ids':input_ids,'output_token_ids':output_ids,
                    'input_tokens':len(input_ids),'output_tokens':len(output_ids),
                    'backend':'cpu-synthetic-replay-not-llm'}
    records=[]
    for row in samples:
        result=predict_component_candidate(row['public_sample'],
            SyntheticBackend([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),
            SyntheticBackend([{'answer':'Synthetic replay fixture; no factual claim.'}]),
            tokenizers={'plan':tokenizer,'qa':tokenizer})
        records.append(result)
    report=verify_records(root,records,{'plan':tokenizer,'qa':tokenizer})
    save(root/'cpu-smoke/records.json',records)
    save(root/'cpu-smoke/verification.json',{**report,'scope':'CPU synthetic replay only',
                                          'new_real_model_calls':0,'training_records':0})
    print(json.dumps(load(root/'cpu-smoke/verification.json')))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['freeze','run','verify','smoke']);parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--workspace',type=Path,default=Path('.'))
    parser.add_argument('--tokenizer-cache',type=Path)
    args=parser.parse_args();root=args.root.resolve()
    if args.stage=='freeze':freeze(args.workspace.resolve(),root)
    elif args.stage=='run':run(root)
    elif args.stage=='verify':verify(root)
    else:
        require(args.tokenizer_cache is not None,'CPU smoke needs a local tokenizer cache')
        smoke(root,args.tokenizer_cache.resolve())
