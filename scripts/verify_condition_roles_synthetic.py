"""合成CPU机制验收，覆盖真假两世界；不是训练采集或数据集准确率。"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from tableqa.condition_roles import RoleContract, run_role_block, run_role_preparation, verify_role_qa, VERSION
from tableqa.contracts import ContractError
from tableqa.core import TableState, run_plan
from tableqa.operation_language import ATOMIC


def bind(q,key,quote,role,operation,after=(),**extra):
    start=q.index(quote)
    return {'id':key,'quote':quote,'question_span':[start,start+len(quote)],'role':role,
            'operation':operation,'after':list(after),**extra}


def verify(output):
    if output.exists():raise FileExistsError(output)
    cases=[]
    def label_case(kind,q,table,conditions,operations,expected,domains=None):
        state=TableState.from_table(table);signature=state.signature()
        contract=RoleContract.from_question(q,conditions,operation_protocol=ATOMIC)
        prepared,working,trace=run_role_preparation(state,operations+[{'op':'abstract'}],contract,
            domains=domains,source_row_ids=frozenset(state.row_ids) if domains is not None else None)
        accepted,done=verify_role_qa(prepared,expected,working,domains=domains,
            source_row_ids=frozenset(state.row_ids) if domains is not None else None)
        wrong,_=verify_role_qa(prepared,1-expected,working,domains=domains,
            source_row_ids=frozenset(state.row_ids) if domains is not None else None)
        if not accepted['accepted'] or wrong['accepted'] or done.tracker.report()['pending_ids'] or state.signature()!=signature:
            raise ValueError('Synthetic semantic/atomicity check failed')
        cases.append({'kind':kind,'question':q,'table':table,'conditions':conditions,'operations':operations,
            'fixture_expected_label':expected,'correct_label_verified':True,'opposite_label_rejected':True,
            'prepared_evidence_unchanged':accepted['actual_prepared_state_unchanged'],
            'preparation_trace':trace,'assertion_verification':accepted})
    q='Dara was selected before round 6.'
    selected={'op':'filter','column':'c0','cmp':'eq','value':'Dara'}
    assertion={'op':'answer','assert':{'kind':'cell','column':'c1','cmp':'lt','value':6,'type':'number'}}
    conditions=[bind(q,'person','Dara','selection',selected),bind(q,'threshold','before round 6','assertion',assertion,['person'])]
    for value in range(-1,10):
        label_case('threshold',q,{'headers':['name','round'],'rows':[['Dara',value],['Mira',2]]},conditions,[selected],int(value<6))
    q='No workers from Peru in sprint.'
    event={'op':'filter','column':'c0','cmp':'eq','value':'sprint'}
    peru={'op':'filter','column':'c1','cmp':'eq','value':'Peru'}
    assertion={'op':'answer','assert':{'kind':'row_count','cmp':'eq','value':0}}
    conditions=[bind(q,'event','sprint','selection',event),bind(q,'country','from Peru','selection',peru,['event']),
                bind(q,'none','No workers','assertion',assertion,['country'])]
    for n in range(3):
        for m in range(3):
            for outside in range(2):
                table={'headers':['event','country'],'rows':[['sprint','Peru']]*n+[['sprint','Chile']]*m+[['walk','Peru']]*outside}
                label_case('absence',q,table,conditions,[event,peru],int(n==0))
                try:
                    run_role_preparation(TableState.from_table(table),[event,{**peru,'cmp':'ne'},{'op':'abstract'}],
                        RoleContract.from_question(q,conditions,operation_protocol=ATOMIC))
                except ContractError:cases[-1]['inverse_filter_rejected']=True
                else:raise ValueError('Inverse filter wrongly satisfied absence')
    q='All cheapest items belong to Delta.'
    minimum={'op':'select','mode':'extreme','column':'c1','which':'min'}
    exception={'op':'filter','column':'c0','cmp':'ne','value':'Delta'}
    conditions=[bind(q,'min','cheapest','selection',minimum),bind(q,'exceptions','belong to Delta','selection',exception,['min']),
                bind(q,'all','All','assertion',assertion,['exceptions'])]
    domains=[{'condition_id':key,'status':'resolved','input_rows':['r0','r1'] if key=='min' else None,
              'output_rows':None if key=='min' else (['r1'] if key=='exceptions' else None)} for key in ('min','exceptions')]
    # 输入全域必须明确；其余侧随fixture变化，不伪造一个通用输出域。
    for left in range(1,4):
        for right in range(1,4):
            table={'headers':['owner','price'],'rows':[['Delta',left],['Echo',right]]}
            actual_domains=[{'condition_id':c['id'],'status':'resolved','input_rows':['r0','r1'] if c['id']=='min' else None,
                            'output_rows':None if c['id']=='min' else ([] if left<right else ['r1'])} for c in conditions]
            label_case('global_min_all_ties',q,table,conditions,[minimum,exception],int(left<right),actual_domains)
            try:
                run_role_preparation(TableState.from_table(table),[{'op':'filter','column':'c0','cmp':'eq','value':'Delta'},
                    minimum,exception,{'op':'abstract'}],RoleContract.from_question(q,conditions,operation_protocol=ATOMIC),
                    domains=actual_domains,source_row_ids=frozenset({'r0','r1'}))
            except ContractError:cases[-1]['pre_shrunk_global_universe_rejected']=True
            else:raise ValueError('Shrinking global scope was accepted')
    for rows in ([],[[None,'a']],[[0,'a'],[None,'b']],[[1,'a'],[1,'a']]):
        for by in ([],['c1']):
            q='Count entries by category.'
            declared={'op':'group_aggregate','by':by,'aggregations':[{'fn':'count','as':'n'}]}
            actual={**declared,'aggregations':[{'fn':'count','column':'c0','as':'n'}]}
            table={'headers':['id','category'],'rows':rows};state=TableState.from_table(table)
            condition=bind(q,'count','Count entries','statistic',declared,count_witness='row_identity')
            final,_,trace=run_role_block(state,[actual],RoleContract.from_question(q,[condition],operation_protocol=ATOMIC))
            expected,_=run_plan(state,[actual],dependency=False,evidence=True)
            if final.signature()!=expected.signature():raise ValueError('Actual count evidence changed')
            cases.append({'kind':'count_row_identity','table':table,'conditions':[condition],
                          'actual_operation':actual,'actual_signature_preserved':True,'trace':trace})
    report={'method':VERSION,'synthetic_cpu_cases':len(cases),'groups':dict(Counter(c['kind'] for c in cases)),
            'passed':len(cases),'new_model_calls':0,'training_records_created':0,
            'official_dataset_accuracy':None,'semantic_human_review_complete':False,'default_changed':False,
            'source_sha256':{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in
                ('tableqa/condition_roles.py','tableqa/contracts.py','tableqa/core.py','scripts/verify_condition_roles_synthetic.py')}}
    output.mkdir(parents=True)
    (output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();verify(args.output)
