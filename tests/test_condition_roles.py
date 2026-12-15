"""用未取自开发题的合成反例验证角色、否定、全局范围及计数见证。"""
import unittest
from copy import deepcopy
from dataclasses import replace
import os
from pathlib import Path
import subprocess
import sys

from tableqa.condition_roles import RoleContract, run_role_block, count_row_identity_witness, run_role_preparation, verify_role_qa
from tableqa.contracts import ContractError
from tableqa.core import TableState, ExecutionError, run_plan
from tableqa.operation_language import ATOMIC, FOUR_TYPES_V1, FOUR_TYPES, encode_operations, decode_operations


def condition(question,key,quote,role,operation,after=(),**extra):
    start=question.index(quote)
    return {'id':key,'quote':quote,'question_span':[start,start+len(quote)],'role':role,
            'operation':operation,'after':list(after),**extra}


class RoleTests(unittest.TestCase):
    def test_simultaneous_domain_errors_choose_same_condition_across_hash_seeds(self):
        code='''from tableqa.core import TableState
from tableqa.condition_roles import RoleContract,run_role_block
q='first A and second A'
op={'op':'filter','column':'c0','cmp':'eq','value':'A'}
conditions=[]
for key,quote in [('a','first A'),('b','second A')]:
    start=q.index(quote)
    conditions.append({'id':key,'quote':quote,'question_span':[start,start+len(quote)],'role':'selection','operation':op,'after':[]})
contract=RoleContract.from_question(q,conditions,operation_protocol='atomic-v6')
state=TableState.from_table({'headers':['x'],'rows':[['A'],['B']]})
domains=[{'condition_id':k,'status':'resolved','input_rows':['r0','r1'],'output_rows':['r0']} for k in ('a','b')]
try:run_role_block(state,[{**op,'cmp':'contains'},op],contract,domains=domains,source_row_ids=frozenset(state.row_ids))
except ValueError as exc:print(str(exc))
'''
        outputs=[]
        for seed in ('1','2','3','4'):
            environment=dict(os.environ);environment['PYTHONHASHSEED']=seed
            outputs.append(subprocess.check_output([sys.executable,'-B','-c',code],
                cwd=Path(__file__).resolve().parents[1],env=environment,text=True).strip())
        self.assertEqual(set(outputs),{'Incorrect explicit input domain: a'})

    def test_negative_assertion_executes_both_true_and_false_without_inverse_filter(self):
        q='No workers from Peru in sprint.'
        event={'op':'filter','column':'c0','cmp':'eq','value':'sprint'}
        country={'op':'filter','column':'c1','cmp':'eq','value':'Peru'}
        assertion={'op':'answer','assert':{'kind':'row_count','cmp':'eq','value':0}}
        conditions=[condition(q,'event','sprint','selection',event),
            condition(q,'country','from Peru','selection',country,['event']),
            condition(q,'none','No workers','assertion',assertion,['country'])]
        for rows,expected in [([['sprint','Chile']],1),([['sprint','Peru'],['sprint','Chile']],0)]:
            state=TableState.from_table({'headers':['event','country'],'rows':rows})
            contract=RoleContract.from_question(q,conditions,operation_protocol=ATOMIC)
            final,done,_=run_role_block(state,[event,country,assertion],contract)
            self.assertEqual(final.answer,expected)
            self.assertFalse(done.tracker.report()['pending_ids'])
            with self.assertRaises(ContractError):
                run_role_block(state,[event,{**country,'cmp':'ne'},assertion],contract)

    def test_global_extreme_then_assertion_cannot_shrink_candidate_universe(self):
        q='The cheapest item belongs to Delta.'
        minimum={'op':'select','mode':'extreme','column':'c1','which':'min'}
        assertion={'op':'answer','assert':{'kind':'cell','column':'c0','cmp':'eq','value':'Delta'}}
        contract=RoleContract.from_question(q,[condition(q,'minimum','cheapest','selection',minimum),
            condition(q,'owner','Delta','assertion',assertion,['minimum'])],operation_protocol=ATOMIC)
        domains=[{'condition_id':'minimum','status':'resolved','input_rows':['r0','r1'],'output_rows':None},
                 {'condition_id':'owner','status':'resolved','input_rows':None,'output_rows':['r1']}]
        state=TableState.from_table({'headers':['owner','price'],'rows':[['Delta',12],['Echo',8]]})
        final,_,_=run_role_block(state,[minimum,assertion],contract,domains=domains,
                                source_row_ids=frozenset(state.row_ids))
        self.assertEqual(final.answer,0)
        signature=state.signature()
        with self.assertRaises(ContractError):
            run_role_block(state,[{'op':'filter','column':'c0','cmp':'eq','value':'Delta'},minimum,assertion],
                           contract,domains=domains,source_row_ids=frozenset(state.row_ids))
        self.assertEqual(state.signature(),signature)
        self.assertEqual(contract.tracker.report()['fulfilled_conditions'],0)

    def test_threshold_is_assertion_and_public_four_types_round_trip(self):
        q='Dara was selected before round 6.'
        selected={'op':'filter','column':'c0','cmp':'eq','value':'Dara'}
        assertion={'op':'answer','assert':{'kind':'cell','column':'c1','cmp':'lt','value':6,'type':'number'}}
        conditions=[condition(q,'person','Dara','selection',selected),
                    condition(q,'round','before round 6','assertion',assertion,['person'])]
        public=[{**c,'operation':encode_operations([c['operation']],FOUR_TYPES_V1)[0]} for c in conditions]
        contract=RoleContract.from_question(q,public,operation_protocol=FOUR_TYPES_V1)
        for value,expected in [(3,1),(6,0),(9,0)]:
            state=TableState.from_table({'headers':['name','round'],'rows':[['Dara',value],['Mira',2]]})
            final,_,_=run_role_block(state,[selected,assertion],contract)
            self.assertEqual(final.answer,expected)
        with self.assertRaises(ContractError):
            RoleContract.from_question(q,[{**conditions[1],'operation':{**selected,'column':'c1'}}],operation_protocol=ATOMIC)

    def test_count_witness_keeps_actual_evidence_and_rejects_other_aggregates(self):
        q='How many entries?'
        declared={'op':'group_aggregate','by':[], 'aggregations':[{'fn':'count','as':'n'}]}
        actual={**declared,'aggregations':[{'fn':'count','column':'c0','as':'n'}]}
        contract=RoleContract.from_question(q,[condition(q,'count','many entries','statistic',declared,
            count_witness='row_identity')],operation_protocol=ATOMIC)
        for rows in [[],[[None,5]],[[None,5],[0,False]],[[1,5],[1,7]]]:
            state=TableState.from_table({'headers':['id','value'],'rows':rows})
            final,done,trace=run_role_block(state,[actual],contract)
            baseline,_=run_plan(state,[actual],dependency=False,evidence=True)
            self.assertEqual(final.signature(),baseline.signature())
            self.assertFalse(done.tracker.report()['pending_ids'])
            self.assertFalse(trace[0]['role_contract']['count_witnesses']['count']['universal_operation_equivalence_proven'])
        state=TableState.from_table({'headers':['id','value'],'rows':[[1,5],[2,7]]})
        self.assertIsNone(count_row_identity_witness(state,declared,
            {**actual,'aggregations':[{'fn':'sum','column':'c0','as':'n'}]}))
        self.assertIsNone(count_row_identity_witness(state,declared,{**actual,'by':['c1']}))
        self.assertIsNone(count_row_identity_witness(state,declared,
            {**actual,'aggregations':[{'fn':'count','column':'missing','as':'n'}]}))

    def test_role_errors_and_failed_assertion_are_atomic(self):
        q='Only Dara before round 6'
        predicate={'op':'filter','column':'c0','cmp':'eq','value':'Dara'}
        assertion={'op':'answer','assert':{'kind':'cell','column':'c1','cmp':'lt','value':6,'type':'number'}}
        conditions=[condition(q,'person','Dara','selection',predicate),
                    condition(q,'round','before round 6','assertion',assertion,['person'])]
        contract=RoleContract.from_question(q,conditions,operation_protocol=ATOMIC)
        state=TableState.from_table({'headers':['name','round'],'rows':[['Mira',2]]})
        signature=state.signature()
        with self.assertRaises(ExecutionError):run_role_block(state,[predicate,assertion],contract)
        self.assertEqual(state.signature(),signature)
        self.assertEqual(contract.tracker.report()['fulfilled_conditions'],0)
        with self.assertRaises(ContractError):
            RoleContract.from_question(q,[{**conditions[0],'count_witness':'row_identity'}],operation_protocol=ATOMIC)

    def test_two_stage_qa_checks_label_without_reopening_or_replacing_evidence(self):
        q='Dara before round 6'
        selected={'op':'filter','column':'c0','cmp':'eq','value':'Dara'}
        assertion={'op':'answer','assert':{'kind':'cell','column':'c1','cmp':'lt','value':6,'type':'number'}}
        contract=RoleContract.from_question(q,[condition(q,'person','Dara','selection',selected),
                    condition(q,'round','before round 6','assertion',assertion,['person'])],operation_protocol=ATOMIC)
        state=TableState.from_table({'headers':['name','round'],'rows':[['Dara',8],['Mira',2]]})
        # 准备链确实使用现行四类v2编码，断言只是单独的校验声明。
        public=encode_operations([selected,{'op':'abstract'}],FOUR_TYPES)
        prepared,working,_=run_role_preparation(state,decode_operations(public,FOUR_TYPES),contract)
        self.assertTrue(prepared.abstracts_ready)
        self.assertFalse(prepared.answered)
        signature=prepared.signature()
        accepted,done=verify_role_qa(prepared,0,working)
        self.assertTrue(accepted['accepted'])
        self.assertFalse(done.tracker.report()['pending_ids'])
        rejected,_=verify_role_qa(prepared,1,working)
        self.assertFalse(rejected['accepted'])
        self.assertEqual(rejected['predicted_label'],1)
        self.assertEqual(prepared.signature(),signature)
        with self.assertRaises(ExecutionError):run_plan(prepared,[assertion])
        with self.assertRaises(ContractError):verify_role_qa(prepared,False,working)
        with self.assertRaises(ContractError):run_role_preparation(state,[{'op':'abstract'}],contract)
        changed=deepcopy(prepared);changed.rows[0]['c1']=2
        with self.assertRaises(ContractError):verify_role_qa(changed,0,working)
        with self.assertRaises(ContractError):verify_role_qa(prepared,0,contract)
        pending=working.tracker.conditions[-1]
        forged=replace(working,tracker=replace(working.tracker,conditions=working.tracker.conditions[:-1]+
            (replace(pending,operation_json=pending.operation_json.replace('6','60')),)))
        with self.assertRaises(ContractError):verify_role_qa(prepared,0,forged)

    def test_all_tied_minima_require_counterexample_scope_not_arbitrary_first(self):
        q='All cheapest items belong to Delta'
        minimum={'op':'select','mode':'extreme','column':'c1','which':'min'}
        counterexample={'op':'filter','column':'c0','cmp':'ne','value':'Delta'}
        assertion={'op':'answer','assert':{'kind':'row_count','cmp':'eq','value':0}}
        contract=RoleContract.from_question(q,[condition(q,'min','cheapest','selection',minimum),
            condition(q,'exceptions','belong to Delta','selection',counterexample,['min']),
            condition(q,'all','All','assertion',assertion,['exceptions'])],operation_protocol=ATOMIC)
        state=TableState.from_table({'headers':['owner','price'],'rows':[['Delta',4],['Echo',4]]})
        prepared,working,trace=run_role_preparation(state,[minimum,counterexample,{'op':'abstract'}],contract)
        self.assertEqual(trace[0]['after']['row_ids'],['r0','r1'])
        self.assertTrue(verify_role_qa(prepared,0,working)[0]['accepted'])

    def test_detail_sum_does_not_include_summary_total_row(self):
        q='The detailed season total is 15.'
        statistic={'op':'group_aggregate','by':[],'aggregations':[{'fn':'sum','column':'c1','as':'n'}]}
        assertion={'op':'answer','assert':{'kind':'cell','column':'n','cmp':'eq','value':15,'type':'number'}}
        contract=RoleContract.from_question(q,[condition(q,'sum','detailed season total','statistic',statistic),
            condition(q,'value','is 15','assertion',assertion,['sum'])],operation_protocol=ATOMIC)
        domains=[{'condition_id':'sum','status':'resolved','input_rows':['r0','r1'],'output_rows':None},
                 {'condition_id':'value','status':'resolved','input_rows':None,'output_rows':['r0','r1']}]
        state=TableState.from_table({'headers':['row kind','value'],'rows':[['season',6],['season',9],['Total',15]]})
        prepared,working,_=run_role_preparation(state,[{'op':'filter','column':'c0','cmp':'ne','value':'Total'},
            statistic,{'op':'abstract'}],contract,domains=domains,source_row_ids=frozenset(state.row_ids))
        self.assertTrue(verify_role_qa(prepared,1,working,domains=domains,source_row_ids=frozenset(state.row_ids))[0]['accepted'])
        with self.assertRaises(ContractError):verify_role_qa(prepared,1,working)
        with self.assertRaises(ContractError):
            run_role_preparation(state,[statistic,{'op':'abstract'}],contract,domains=domains,
                                 source_row_ids=frozenset(state.row_ids))

    def test_alternative_values_require_membership_not_successive_equalities(self):
        q='Count entries from 2004 and 2007.'
        selection={'op':'filter','column':'c0','cmp':'in','value':[2004,2007],'type':'number'}
        assertion={'op':'answer','assert':{'kind':'row_count','cmp':'eq','value':2}}
        contract=RoleContract.from_question(q,[condition(q,'years','2004 and 2007','selection',selection),
            condition(q,'count','Count entries','assertion',assertion,['years'])],operation_protocol=ATOMIC)
        state=TableState.from_table({'headers':['year'],'rows':[[2004],[2007],[2008]]})
        prepared,working,_=run_role_preparation(state,[selection,{'op':'abstract'}],contract)
        self.assertTrue(verify_role_qa(prepared,1,working)[0]['accepted'])
        with self.assertRaises(ContractError):
            run_role_preparation(state,[{**selection,'cmp':'eq','value':2004},{**selection,'cmp':'eq','value':2007},
                                       {'op':'abstract'}],contract)
