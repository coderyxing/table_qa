"""显式schema合成声明图→独立规划→QA完整CPU重放；不迁移真实研究题声明。

input_from只由合成fixture事先给定的单前置依赖构造，不从实际计划或
答案反推。39条已知fixture不是模型能力评估；另外重放200旧真实记录
只验证新注册分支没有改变旧协议行为。
"""
import argparse
import hashlib
import json
from pathlib import Path

from tableqa.data import digest
from tableqa.inference import Settings
from tableqa.models import ReplayModel
from tableqa.role_pipeline import predict,replay
from tableqa.role_scope_schema_v2 import PIPELINE_METHOD


def verify(workspace,source,output):
    from transformers import AutoTokenizer
    if output.exists():raise FileExistsError(output)
    fixtures=json.loads((source/'fixtures.json').read_text(encoding='utf-8'))
    old=json.loads((source/'records.json').read_text(encoding='utf-8'))
    if len(fixtures)!=39 or len(old)!=39:raise ValueError('Expected fixed39 synthetic sources')
    tokenizers={}
    for role,name in [('teacher','teacher-tokenizer'),('qa','qa-tokenizer')]:
        cache=workspace/'runs/hitab-extension-20261117'/name
        identity=json.loads((cache/'verification.json').read_text())
        for filename,entry in identity['files'].items():
            if hashlib.sha256((cache/filename).read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Tokenizer changed')
        tokenizers[role]=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    class Fixture(ReplayModel):
        def __init__(self,responses,tokenizer):super().__init__(responses);self.tokenizer=tokenizer
        def generate(self,messages):
            response=super().generate(messages)
            ids=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
            output=self.tokenizer.encode(response['text'],add_special_tokens=False)
            return {**response,'raw_text':response['text'],'input_token_ids':ids,'output_token_ids':output,
                    'input_tokens':len(ids),'output_tokens':len(output),'backend':'cpu-fixture-not-llm',
                    'input_limit_enforced':False}
    records=[];cfg=Settings(mode='A4',operation_protocol='four-types-v2')
    for fixture,original in zip(fixtures,old):
        sample={'dataset':'synthetic','id':original['id'],'task':'verification',
                'question':fixture['question'],'table':fixture['table'],'reference':'PRIVATE_FIXTURE_MARKER'}
        replay(sample,original,cfg)
        wire={k:v for k,v in fixture['declaration'].items() if k!='domains'}
        wire=json.loads(json.dumps(wire))
        for c in wire['conditions']:
            if len(c['after'])>1:raise ValueError('Do not guess a multi-parent fixture scope')
            c['input_from']=c['after'][0] if c['after'] else 'source'
        result=predict(sample,Fixture([json.dumps(wire,separators=(',',':')),fixture['plan']],tokenizers['teacher']),
            Fixture([{'answer':fixture['fixture_expected_label']}],tokenizers['qa']),cfg,
            declaration_protocol='explicit_scope_schema_v2')
        if result['status']!='ok':raise ValueError(f'{sample["id"]}: {result["failure"]}')
        for field in ('answer','operations','prepared_signature'):
            if result[field]!=original[field]:raise ValueError('Actual execution changed: '+field)
        if result['generation_trace'][-1]['messages']!=original['generation_trace'][-1]['messages']:
            raise ValueError('Same prepared evidence must keep original QA messages')
        if 'role_domains' in json.loads(result['generation_trace'][1]['messages'][1]['content']):
            raise ValueError('Program-computed row enumeration leaked into planning payload')
        replay(sample,result,cfg,declaration_protocol='explicit_scope_schema_v2')
        hidden={**sample,'reference':'CHANGED','highlighted_cells':[['PRIVATE']]}
        replay(hidden,result,cfg,declaration_protocol='explicit_scope_schema_v2')
        for entry in result['generation_trace']:
            response=entry['response'];tok=tokenizers['qa' if entry['phase']=='qa' else 'teacher']
            if (tok.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)!=response['input_token_ids'] or
                    tok.decode(response['output_token_ids'],skip_special_tokens=True)!=response['raw_text']):
                raise ValueError('Actual CPU input/output token arrays differ')
        records.append(result)
    # 原200已完整独立验收后，另用当前工作区重放旧两协议；不加载原权重。
    legacy=workspace/'runs/p0-compact-role-pair-execution-20261202'
    proof=json.loads((legacy/'local-independent-replay.json').read_text())
    if proof['records_independently_replayed']!=200:raise ValueError('Actual old200 replay proof required')
    root=legacy/'final-verified';manifest=json.loads((root/'archive-manifest.json').read_text())['files']
    for name,value in manifest.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=value:raise ValueError('Old original changed: '+name)
    for arm in ('expanded','compact_ranges'):
        samples=json.loads((root/arm/'samples.json').read_text())
        for i,sample in enumerate(samples):
            record=json.loads((root/arm/'results'/f'{i:03d}.json').read_text())
            replay(sample,record,Settings(**record['identity']['settings']),declaration_protocol=arm)
    report={'method':PIPELINE_METHOD,'synthetic_sources':39,'synthetic_records_replayed':39,
        'actual_cpu_token_message_response_pairs':117,'same_actual_operations_and_prepared_state':True,
        'same_original_qa_messages':True,'old_default_synthetic_records_replayed':39,
        'old_real_records_replayed_in_current_workspace':200,'old_payloads_preserved':len(manifest),
        'real_model_calls':0,'input_limit_enforced':False,'training_records_created':0,
        'model_can_generate_new_schema':'not_proven','question_semantics_or_false_rejection_proven':False,
        'new_accuracy':None,'records_hash':digest(records),
        'source_sha256':{name:hashlib.sha256((workspace/name).read_bytes()).hexdigest() for name in (
            'tableqa/role_scope_declarations.py','tableqa/role_pipeline.py','tableqa/condition_roles.py',
            'tableqa/core.py','tableqa/contracts.py','scripts/verify_explicit_scope_pipeline_v2.py','tableqa/role_scope_schema_v2.py')}}
    output.mkdir(parents=True)
    for name,value in [('report',report),('records',records)]:
        (output/(name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();verify(Path(__file__).resolve().parents[1],args.source,args.output)
