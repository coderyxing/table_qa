"""固定新train100的真实tokenizer消息检查；三阶段为占位fixture，不是模型成绩。"""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from tableqa.data import digest
from tableqa.models import ReplayModel
from tableqa.role_pipeline import predict,replay,declaration_api
from scripts.run_accuracy_study import cfg


def preflight(workspace,sources,output,*,declaration_protocol='expanded'):
    from transformers import AutoTokenizer
    _,method=declaration_api(declaration_protocol)
    if output.exists():raise FileExistsError(output)
    samples=json.loads((sources/'samples.json').read_text(encoding='utf-8'))
    selection=json.loads((sources/'report.json').read_text(encoding='utf-8'))
    if len(samples)!=100 or digest(samples)!=selection['samples_hash'] or any(
            s['dataset']!='tabfact' or s['split']!='train' for s in samples):raise ValueError('Frozen train100 changed')
    models={};tokenizers={};identities={}
    for role in ('teacher','qa'):
        cache=workspace/'runs/hitab-extension-20261117'/('teacher-tokenizer' if role=='teacher' else 'qa-tokenizer')
        identity=json.loads((cache/'verification.json').read_text(encoding='utf-8'))
        for name,entry in identity['files'].items():
            if hashlib.sha256((cache/name).read_bytes()).hexdigest()!=entry['sha256']:raise ValueError('Tokenizer changed')
        tokenizers[role]=AutoTokenizer.from_pretrained(str(cache),local_files_only=True,trust_remote_code=False)
        identities[role]=identity
    class Fixture(ReplayModel):
        def __init__(self,responses,tokenizer):super().__init__(responses);self.tokenizer=tokenizer
        def generate(self,messages):
            response=super().generate(messages)
            ids=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
            output_ids=self.tokenizer.encode(response['text'],add_special_tokens=False)
            return {**response,'raw_text':response['text'],'input_token_ids':ids,'output_token_ids':output_ids,
                    'input_tokens':len(ids),'output_tokens':len(output_ids),'backend':'cpu-fixture-not-llm',
                    'token_source':'actual_tokenizer_cpu_fixture','input_limit_enforced':False,
                    'fixture_output_over512':len(output_ids)>512}
    records=[];lengths={p:[] for p in ('declaration','plan','qa')};output_lengths={p:[] for p in lengths}
    for sample in samples:
        rows=[f'r{i}' for i in range(len(sample['table']['rows']))]
        # 仅作同入口消息长度见证的占位声明，明确不代表当前真实题意或充分证据。
        declaration={'conditions':[{'id':'fixture','quote':sample['question'],'role':'assertion','after':[],
            'assertion':{'kind':'row_count','cmp':'ge','value':0}}],
            'domains':[{'condition_id':'fixture','status':'resolved','input_rows':rows,'output_rows':rows}],
            'unresolved':False,'issues':[]}
        if declaration_protocol=='compact_ranges':
            from tableqa.row_domain_codec import transform
            # 仅改变声明传输；解码后的规划范围与原协议一致。
            declaration=json.dumps(transform(declaration,len(rows)),ensure_ascii=False,separators=(',',':'))
        elif declaration_protocol=='explicit_scope_schema_v2':
            declaration.pop('domains')
            declaration['conditions'][0]['input_from']='source'
            declaration=json.dumps(declaration,ensure_ascii=False,separators=(',',':'))
        record=predict(sample,Fixture([declaration,{'operations':[{'op':'Generate_key_rows_abstract'}]}],tokenizers['teacher']),
                       Fixture([{'answer':1}],tokenizers['qa']),cfg(),declaration_protocol=declaration_protocol)
        if record['status']!='ok':raise ValueError('CPU entry fixture failed: '+str(record['failure']))
        replay(sample,record,cfg(),declaration_protocol=declaration_protocol)
        hidden=deepcopy(sample);hidden['reference']='PRIVATE_REFERENCE_NOT_VISIBLE';hidden['highlighted_cells']=[['PRIVATE']]
        replay(hidden,record,cfg(),declaration_protocol=declaration_protocol)
        for entry in record['generation_trace']:
            phase=entry['phase'];tokenizer=tokenizers['qa' if phase=='qa' else 'teacher'];response=entry['response']
            actual=tokenizer.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)
            if actual!=response['input_token_ids'] or tokenizer.decode(response['output_token_ids'],skip_special_tokens=True)!=response['raw_text']:
                raise ValueError('Actual entry messages/input IDs or output fixture decode differ')
            lengths[phase].append(len(actual));output_lengths[phase].append(response['output_tokens'])
        records.append(record)
    repair_records=[];repair_groups={}
    if declaration_protocol=='explicit_scope_schema_v2':
        # 三个独立场景各只消耗同一全题修复预算，不把三个场景拼成一题。
        for index,(sample,normal) in enumerate(zip(samples,records)):
            wire=json.loads(normal['generation_trace'][0]['response']['text'])
            good_plan={'operations':[{'op':'Generate_key_rows_abstract'}]}
            bad_wire=deepcopy(wire)
            bad_wire['conditions'][0]['operation']=bad_wire['conditions'][0].pop('assertion')
            bad_plan={'operations':[{'op':'Delete_unrelated_column','keep_columns':['c999']},
                                    {'op':'Generate_key_rows_abstract'}]}
            scenarios={'declaration_schema':([bad_wire,wire,good_plan],[{'answer':1}]),
                       'plan_column':([wire,bad_plan,good_plan],[{'answer':1}]),
                       'qa_schema':([wire,good_plan],[{'answer':True},{'answer':1}])}
            for case,(plans,answers) in scenarios.items():
                row=predict(sample,Fixture(plans,tokenizers['teacher']),Fixture(answers,tokenizers['qa']),cfg(),
                            declaration_protocol=declaration_protocol)
                if row['status']!='ok' or row['metrics']['model_calls']!=4 or row['metrics']['repairs']!=1:
                    raise ValueError('Shared-repair fixture failed: '+case)
                replay(sample,row,cfg(),declaration_protocol=declaration_protocol)
                hidden=deepcopy(sample);hidden['reference']='PRIVATE_REFERENCE_NOT_VISIBLE';hidden['highlighted_cells']=[['PRIVATE']]
                replay(hidden,row,cfg(),declaration_protocol=declaration_protocol)
                counts=Counter()
                for entry in row['generation_trace']:
                    tok=tokenizers['qa' if entry['phase']=='qa' else 'teacher'];response=entry['response']
                    ids=tok.apply_chat_template(entry['messages'],tokenize=True,add_generation_prompt=True)
                    if ids!=response['input_token_ids'] or tok.decode(response['output_token_ids'],skip_special_tokens=True)!=response['raw_text']:
                        raise ValueError('Actual repair-entry token messages differ')
                    counts[entry['phase']]+=1
                    if counts[entry['phase']]>1:
                        repair_groups.setdefault(case,[]).append(len(ids))
                repair_records.append({'sample_index':index,'case':case,'record':row})
    groups={phase:{'n':len(v),'maximum_input':max(v),'input_over3584':sum(x>3584 for x in v),
                   'fixture_max_output':max(output_lengths[phase]),
                   'fixture_output_over512':sum(x>512 for x in output_lengths[phase])} for phase,v in lengths.items()}
    report={'method':method,'sources':100,'samples_hash':digest(samples),'groups':groups,
        'teacher_and_qa_tokenizer_identities':identities,'actual_entry_fixture_records_replayed':100,
        'actual_cpu_input_ids_and_fixture_decode_verified':True,'real_model_calls':0,
        'synthetic_backend_calls':300,'input_limit_enforced_in_fixture':False,
        'declaration_first_inputs_are_fully_known':True,'real_plan_qa_and_repair_budget_verified':False,
        'fixture_semantically_related_to_question':False,'fixture_is_training_or_accuracy_data':False,
        'weights_loaded':False,'training_records_created':0,'gpu_started':False,
        'records_hash':digest(records),'selection_report_sha256':hashlib.sha256((sources/'report.json').read_bytes()).hexdigest(),
        'source_sha256':{p:hashlib.sha256((workspace/p).read_bytes()).hexdigest() for p in (
            'tableqa/role_declarations.py','tableqa/role_pipeline.py','tableqa/condition_roles.py',
            'scripts/preflight_role_training.py','scripts/prepare_role_train_sources.py')}}
    if declaration_protocol=='compact_ranges':
        report['declaration_protocol']=declaration_protocol
        report['source_sha256'].update({p:hashlib.sha256((workspace/p).read_bytes()).hexdigest() for p in (
            'tableqa/compact_role_declarations.py','tableqa/row_domain_codec.py')})
    elif declaration_protocol=='explicit_scope_schema_v2':
        from tableqa.role_scope_declarations import COMPILER
        from tableqa.role_scope_schema_v2 import METHOD
        report.update(declaration_protocol=declaration_protocol,scope_compiler=COMPILER,declaration_method=METHOD)
        # 新CPU证据绑定全部推理模块，防止仅核对顶层入口而漏掉执行器变化。
        report['source_sha256'].update({p.relative_to(workspace).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (workspace/'tableqa').rglob('*.py')})
        for name in ('scripts/run_accuracy_study.py','scripts/run_role_train_study.py'):
            report['source_sha256'][name]=hashlib.sha256((workspace/name).read_bytes()).hexdigest()
        report.update(repair_fixture_records_replayed=len(repair_records),repair_actual_message_pairs=1200,
            repair_records_hash=digest(repair_records),repair_groups={case:{'n':len(v),'max_retry_input':max(v),
                'retry_input_over3584':sum(n>3584 for n in v)} for case,v in repair_groups.items()})
    output.mkdir(parents=True)
    for name,value in [('report',report),('records',records)]:
        (output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if repair_records:
        (output/'repair-records.json').write_text(json.dumps(repair_records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('sources','groups','actual_entry_fixture_records_replayed','real_model_calls',
                                         'real_plan_qa_and_repair_budget_verified')},ensure_ascii=False))
    if repair_records:print(json.dumps({'repair_fixture_records':len(repair_records),'repair_groups':report['repair_groups']},ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--declaration-protocol',choices=('expanded','compact_ranges','explicit_scope_schema_v2'),default='expanded')
    args=parser.parse_args();preflight(Path(__file__).resolve().parents[1],args.sources,args.output,
                                     declaration_protocol=args.declaration_protocol)
