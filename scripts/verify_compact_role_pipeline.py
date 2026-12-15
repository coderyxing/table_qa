"""用既有合成场景核对紧凑声明的真实入口、token IDs及独立重放。

不加载权重，不读取官方答案，不把研究者构造的声明视作模型输出。
旧记录在当前默认入口重放，用于发现兼容性回归，不重写原件。
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from tableqa.data import digest
from tableqa.inference import Settings
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES
from tableqa.role_pipeline import predict, replay, COMPACT_METHOD
from tableqa.row_domain_codec import transform


def verify(workspace,source,output):
    from transformers import AutoTokenizer
    if output.exists():raise FileExistsError(output)
    fixtures=json.loads((source/'fixtures.json').read_text(encoding='utf-8'))
    originals=json.loads((source/'records.json').read_text(encoding='utf-8'))
    if len(fixtures)!=len(originals) or not fixtures:raise ValueError('Complete fixture/record pairs required')
    tokenizers={}
    for role,name in [('teacher','teacher-tokenizer'),('qa','qa-tokenizer')]:
        cache=workspace/'runs/hitab-extension-20261117'/name
        identity=json.loads((cache/'verification.json').read_text(encoding='utf-8'))
        for filename,entry in identity['files'].items():
            if hashlib.sha256((cache/filename).read_bytes()).hexdigest()!=entry['sha256']:
                raise ValueError('Tokenizer identity changed')
        tokenizers[role]=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
    class Fixture(ReplayModel):
        def __init__(self,responses,tokenizer):super().__init__(responses);self.tokenizer=tokenizer
        def generate(self,messages):
            response=super().generate(messages)
            input_ids=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
            output_ids=self.tokenizer.encode(response['text'],add_special_tokens=False)
            return {**response,'raw_text':response['text'],'input_token_ids':input_ids,
                    'output_token_ids':output_ids,'input_tokens':len(input_ids),'output_tokens':len(output_ids),
                    'backend':'cpu-fixture-not-llm','input_limit_enforced':False}
    records=[];cases=[]
    settings=Settings(mode='A4',operation_protocol=FOUR_TYPES)
    for fixture,original in zip(fixtures,originals):
        sample={'dataset':'synthetic','id':original['id'],'task':'verification',
                'question':fixture['question'],'table':fixture['table'],'reference':'PRIVATE_FIXTURE_MARKER'}
        replay(sample,original,settings)
        wire=transform(fixture['declaration'],len(sample['table']['rows']))
        text=json.dumps(wire,ensure_ascii=False,separators=(',',':'))
        candidate=predict(sample,Fixture([text,fixture['plan']],tokenizers['teacher']),
            Fixture([{'answer':fixture['fixture_expected_label']}],tokenizers['qa']),settings,
            declaration_protocol='compact_ranges')
        if candidate['status']!='ok':raise ValueError(str(candidate['failure']))
        for field in ('answer','operations','execution_trace','prepared_signature','qa_verification'):
            if candidate[field]!=original[field]:raise ValueError('Changed execution/evidence: '+field)
        for index in (1,2):
            if candidate['generation_trace'][index]['messages']!=original['generation_trace'][index]['messages']:
                raise ValueError('Changed downstream messages')
        replay(sample,candidate,settings,declaration_protocol='compact_ranges')
        private=deepcopy(sample);private['reference']='CHANGED';private['highlighted_cells']=[['SECRET']]
        replay(private,candidate,settings,declaration_protocol='compact_ranges')
        for event in candidate['generation_trace']:
            tok=tokenizers['qa' if event['phase']=='qa' else 'teacher'];response=event['response']
            if tok.apply_chat_template(event['messages'],tokenize=True,add_generation_prompt=True)!=response['input_token_ids']:
                raise ValueError('Actual input token IDs differ')
            if tok.decode(response['output_token_ids'],skip_special_tokens=True)!=response['raw_text']:
                raise ValueError('Fixture output decode differs')
        cases.append({'id':sample['id'],'kind':fixture['kind'],
            'phase_lengths':{e['phase']:{'input':e['response']['input_tokens'],'output':e['response']['output_tokens']}
                             for e in candidate['generation_trace']}})
        records.append(candidate)
    report={'method':COMPACT_METHOD,'synthetic_sources':len(records),'old_default_records_replayed':len(records),
        'compact_records_replayed':len(records),'actual_cpu_token_pairs_verified':3*len(records),
        'execution_evidence_and_downstream_messages_equal':True,'real_model_calls':0,'gpu_started':False,
        'input_limit_enforced':False,'model_can_generate_protocol':'not_proven','accuracy_improvement':None,
        'training_approved':False,'records_hash':digest(records),
        'source_sha256':{name:hashlib.sha256((workspace/name).read_bytes()).hexdigest() for name in (
            'tableqa/compact_role_declarations.py','tableqa/role_pipeline.py','tableqa/row_domain_codec.py',
            'scripts/verify_compact_role_pipeline.py')},
        'fixture_sha256':{name:hashlib.sha256((source/name).read_bytes()).hexdigest()
                          for name in ('fixtures.json','records.json')}}
    output.mkdir(parents=True)
    for name,value in [('report',report),('cases',cases),('records',records)]:
        (output/(name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();verify(Path(__file__).resolve().parents[1],args.source,args.output)
