"""真实三阶段入口的合成后端闭环；不是GPU生成、训练或基准成绩。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.inference import Settings
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES, encode_operations
from tableqa.role_pipeline import predict, replay, METHOD


def verify(source,output):
    if output.exists():raise FileExistsError(output)
    cases=json.loads((source/'cases.json').read_text(encoding='utf-8'))
    fixtures=[]
    for case in cases:
        if case['kind']=='count_row_identity':continue
        domains={}
        for step in case['preparation_trace']+case['assertion_verification']['verification_trace']:
            for key in step['role_contract']['satisfied_here']:
                domains[key]={'condition_id':key,'status':'resolved',
                    'input_rows':step['role_contract']['input_row_ids'],
                    'output_rows':step['role_contract']['output_row_ids']}
        conditions=[]
        for condition in case['conditions']:
            value={k:condition[k] for k in ('id','quote','role','after')}
            if value['role']=='assertion':value['assertion']=condition['operation']['assert']
            else:value['operation']=encode_operations([condition['operation']],FOUR_TYPES)[0]
            if 'count_witness' in condition:value['count_witness']=condition['count_witness']
            conditions.append(value)
        fixtures.append({'kind':case['kind'],'question':case['question'],'table':case['table'],
            'declaration':{'conditions':conditions,'domains':list(domains.values()),'unresolved':False,'issues':[]},
            'plan':{'operations':encode_operations(case['operations']+[{'op':'abstract'}],FOUR_TYPES)},
            'fixture_expected_label':case['fixture_expected_label']})
    # 另补统计角色的完整三阶段链，实际count列与声明可选列不同，仍保留真实来源。
    fixtures.append({'kind':'count_with_qa','question':'Dara has exactly 2 entries.',
        'table':{'headers':['Name','Entry'],'rows':[['Dara','x'],['Dara','y'],['Mira','z']]},
        'declaration':{'conditions':[
            {'id':'person','quote':'Dara','role':'selection','after':[],
             'operation':{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'Dara'}},
            {'id':'count','quote':'entries','role':'statistic','after':['person'],'count_witness':'row_identity',
             'operation':{'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
                          'aggregations':[{'fn':'count','as':'n'}]}},
            {'id':'check','quote':'exactly 2','role':'assertion','after':['count'],
             'assertion':{'kind':'cell','column':'n','cmp':'eq','value':2,'type':'number'}}],
            'domains':[{'condition_id':k,'status':'resolved','input_rows':['r0','r1','r2'] if k=='person' else ['r0','r1'],
                        'output_rows':['r0','r1']} for k in ('person','count','check')],
            'unresolved':False,'issues':[]},
        'plan':{'operations':[{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'Dara'},
            {'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
             'aggregations':[{'fn':'count','column':'c1','as':'n'}]}, {'op':'Generate_key_rows_abstract'}]},
        'fixture_expected_label':1})
    records=[];audits=[]
    cfg=Settings(mode='A4',operation_protocol=FOUR_TYPES)
    for i,fixture in enumerate(fixtures):
        sample={'dataset':'synthetic','id':f'role-fixture:{i}','task':'verification',
                'question':fixture['question'],'table':fixture['table'],'reference':'PRIVATE_FIXTURE_MARKER'}
        result=predict(sample,ReplayModel([fixture['declaration'],fixture['plan']]),
                       ReplayModel([{'answer':fixture['fixture_expected_label']}]),cfg)
        if result['status']!='ok' or result['answer']!=fixture['fixture_expected_label']:
            raise ValueError(f'Pipeline fixture failed: {i}: {result["failure"]}')
        if any(e['response']['backend']!='replay' for e in result['generation_trace']):
            raise ValueError('Only synthetic backend allowed')
        if 'PRIVATE_FIXTURE_MARKER' in json.dumps([e['messages'] for e in result['generation_trace']]):
            raise ValueError('Private fixture reference reached model')
        audits.append(replay(sample,result,cfg));records.append(result)
    report={'method':METHOD,'synthetic_sources':len(fixtures),'groups':dict(Counter(f['kind'] for f in fixtures)),
        'records_replayed':len(audits),'synthetic_backend_calls':sum(r['metrics']['model_calls'] for r in records),
        'new_real_model_calls':0,'training_records_created':0,'actual_model_token_ids_verified':False,
        'semantic_correctness':'not_proven','official_dataset_accuracy':None,'default_changed':False,
        'source_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in
            [source/'cases.json',Path('tableqa/condition_roles.py'),Path('tableqa/role_declarations.py'),
             Path('tableqa/role_pipeline.py'),Path('scripts/verify_role_pipeline_synthetic.py')]}}
    output.mkdir(parents=True)
    for name,value in [('report',report),('fixtures',fixtures),('records',records),('replay',audits)]:
        (output/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();verify(args.source,args.output)
