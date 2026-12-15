"""两阶段原型：真实投影、原行/层级保留、不可复活列及共享预算。"""
from copy import deepcopy
import json
import unittest

from tests import test_hitab as fixtures
from scripts.run_accuracy_study import cfg
from tableqa.hitab import encode_table
from tableqa.hitab_schema_first import schema_catalog,prepare,answer
from tableqa.models import ReplayModel


class HiTabSchemaFirstTests(unittest.TestCase):
    def setUp(self):
        self.sample=fixtures.HiTabAdapterTests().sample()
        self.project={'operations':[{'op':'Delete_unrelated_column','keep_columns':['c0','c1','c3','c4']}]}
        self.finish={'operations':[{'op':'Generate_key_rows_abstract'}]}

    def test_schema_has_no_body_or_supervision_and_projection_retains_every_row(self):
        raw=fixtures.raw_table();raw['texts'][2][1]='BODY_SECRET';table,metadata=encode_table(raw)
        s=dict(self.sample,table=table,_hitab=metadata)
        catalog=schema_catalog(s)
        self.assertNotIn('BODY_SECRET',json.dumps(catalog))
        self.assertNotIn('ANSWER_SECRET',json.dumps(catalog))
        self.assertEqual(catalog['mandatory_columns'],['c0','c3','c4'])
        p=prepare(s,ReplayModel([self.project,self.finish]),cfg())
        self.assertEqual(p['status'],'prepared')
        self.assertEqual(p['trace'][0]['after']['row_ids'],['r0','r1','r2','r3'])
        self.assertEqual(p['trace'][0]['after']['rows'][2]['c1'],'BODY_SECRET')
        second=p['generation_trace'][1]['messages']
        self.assertIn('BODY_SECRET',str(second))
        q=answer(s,p,ReplayModel([{'answer':['BODY_SECRET']}]),cfg())
        self.assertEqual(q['status'],'ok')
        self.assertEqual(q['metrics']['model_calls'],3)

    def test_required_columns_and_only_projection_are_enforced(self):
        for bad in [{'operations':[{'op':'Delete_unrelated_column','keep_columns':['c1']}]},
                    {'operations':[{'op':'Select_key_rows','mode':'first','n':1}]}]:
            p=prepare(self.sample,ReplayModel([bad,self.project,self.finish]),cfg())
            self.assertEqual(p['status'],'prepared')
            self.assertEqual(p['metrics']['repairs'],1)
            q=answer(self.sample,p,ReplayModel([{'answer':'bad'}]),cfg())
            self.assertEqual(q['status'],'failed');self.assertEqual(q['metrics']['model_calls'],4)

    def test_removed_column_is_not_resurrected_on_second_stage_failure(self):
        bad={'operations':[{'op':'Select_key_rows','mode':'filter','column':'c2','cmp':'eq','value':'x'},
                           {'op':'Generate_key_rows_abstract'}]}
        p=prepare(self.sample,ReplayModel([self.project,bad,bad]),cfg())
        self.assertEqual(p['status'],'failed')
        self.assertEqual(len(p['operations']),1)
        self.assertEqual(p['trace'][0]['after']['columns'],['c0','c1','c3','c4'])
        q=answer(self.sample,p,None,cfg());self.assertEqual(q['status'],'failed')
        self.assertEqual(q['generation_trace'],[])

    def test_reference_isolation_and_source_binding(self):
        p=prepare(self.sample,ReplayModel([self.project,self.finish]),cfg())
        changed=deepcopy(self.sample);changed['reference']=['OTHER'];changed['_supervision']={'linked_cells':'PRIVATE'}
        q=answer(changed,p,ReplayModel([{'answer':[2]}]),cfg());self.assertEqual(q['status'],'ok')
        self.assertNotIn('PRIVATE',str(q['initial_messages']))
        changed=deepcopy(self.sample);changed['question']='Changed'
        with self.assertRaises(ValueError):answer(changed,p,None,cfg())

    def test_initial_context_failure_is_preserved_and_qa_gets_no_fake_input(self):
        from tableqa.models import ContextLimitError
        class TooLong:
            def generate(self,messages):raise ContextLimitError(4000,3584)
        p=prepare(self.sample,TooLong(),cfg())
        self.assertEqual(p['status'],'failed');self.assertEqual(p['operations'],[])
        self.assertEqual(p['metrics']['input_context_overflow'],1)
        q=answer(self.sample,p,None,cfg());self.assertEqual(q['status'],'failed')

    def test_projection_uses_one_of_eight_operation_slots(self):
        too_many={'operations':[{'op':'Select_key_rows','mode':'first','n':4}]*7+
                               [{'op':'Generate_key_rows_abstract'}]}
        p=prepare(self.sample,ReplayModel([self.project,too_many,too_many]),cfg())
        self.assertEqual(p['status'],'failed')
        self.assertEqual(len(p['operations']),1)

    def test_all_column_control_rejects_removal_and_binds_variant(self):
        all_columns={'operations':[{'op':'Delete_unrelated_column','keep_columns':['c0','c1','c2','c3','c4']}]}
        p=prepare(self.sample,ReplayModel([self.project,all_columns,self.finish]),cfg(),'all_columns')
        self.assertEqual(p['status'],'prepared');self.assertEqual(p['metrics']['repairs'],1)
        self.assertEqual(p['trace'][0]['after']['columns'],['c0','c1','c2','c3','c4'])
        self.assertIn('retain EVERY',p['generation_trace'][0]['messages'][0]['content'])
        with self.assertRaises(ValueError):answer(self.sample,p,None,cfg())
        q=answer(self.sample,p,ReplayModel([{'answer':[2]}]),cfg(),'all_columns')
        self.assertEqual(q['status'],'ok');self.assertEqual(q['metrics']['model_calls'],4)


if __name__=='__main__':
    unittest.main()
