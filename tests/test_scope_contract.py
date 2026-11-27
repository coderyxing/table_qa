"""范围/完整性候选只改变提示；现有四类操作仍由模型显式选择参数。"""
from copy import deepcopy
import json
import unittest

from tableqa import scope_contract, r2_policy_messages
from tableqa.component_runtime import predict_component_candidate
from tableqa.fixed_context_qa import run_fixed_qa
from tableqa.models import ReplayModel
from tests.test_component_context import sample, plan


class ScopeContractTests(unittest.TestCase):
    def test_compact_json_keeps_every_state_value_and_original_rules(self):
        source=sample();source['table']['rows'][0][3]='two  spaces\nand newline'
        a=r2_policy_messages.plan_messages(source)
        b=scope_contract.plan_messages(source)
        self.assertEqual(json.loads(a[1]['content']),json.loads(b[1]['content']))
        self.assertTrue(b[0]['content'].startswith(a[0]['content']))
        self.assertIn('by:[]',b[0]['content'])
        self.assertIn('by:["c1"]',b[0]['content'])

    def test_existing_two_stage_aggregation_can_compute_global_total(self):
        source=sample()
        source['question']='What is the combined record across A and B?'
        operations=plan()
        operations[1]={'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
            'aggregations':[{'fn':'sum','column':'wins','as':'wins'},
                            {'fn':'sum','column':'losses','as':'losses'}]}
        messages,trace=scope_contract.qa_messages(source,operations)
        payload=json.loads(messages[1]['content'])
        self.assertEqual(payload['evidence']['rows'][0]['values'],[21,9])
        self.assertEqual([r['row_id'] for r in payload['source_context']['evidence']['rows']],['r0','r1','r2'])
        self.assertEqual(len(trace),3)

    def test_prompt_does_not_automatically_change_recorded_group_scope(self):
        operations=plan();before=deepcopy(operations)
        a,ta=r2_policy_messages.qa_messages(sample(),operations,'source_rows')
        b,tb=scope_contract.qa_messages(sample(),operations)
        self.assertEqual(ta,tb)
        self.assertEqual(json.loads(a[1]['content']),json.loads(b[1]['content']))
        self.assertTrue(b[0]['content'].startswith(a[0]['content']))
        self.assertEqual(operations,before)

    def test_no_component_path_and_hidden_fields_stay_unchanged(self):
        source=sample();dirty=deepcopy(source)
        dirty.update(reference='SECRET_REFERENCE',highlighted_cells=[[99,99]])
        self.assertEqual(scope_contract.plan_messages(source),scope_contract.plan_messages(dirty))
        self.assertEqual(scope_contract.qa_messages(source,plan()),scope_contract.qa_messages(dirty,plan()))
        plain=[{'op':'Generate_key_rows_abstract'}]
        self.assertEqual(scope_contract.qa_messages(source,plain),r2_policy_messages.qa_messages(source,plain,'source_rows'))

    def test_new_fixed_qa_variant_counts_only_real_qa_stage(self):
        result=run_fixed_qa(sample(),plan(),ReplayModel([{'answer':'Synthetic only.'}]),
                            plan_repairs_used=0,variant='r2_scope_contract')
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['new_model_calls'],1)
        self.assertEqual(result['new_teacher_calls'],0)
        self.assertIn('winning percentage',result['qa_generation_trace'][0]['messages'][0]['content'])

    def test_contract_does_not_open_standalone_derive(self):
        forbidden=[{'op':'derive','as':'answer','expression':100},{'op':'Generate_key_rows_abstract'}]
        result=predict_component_candidate(sample(),ReplayModel([{'operations':forbidden}]*2),
                                          ReplayModel([]),plan_variant='r2_scope_contract')
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['metrics']['phase_calls'],{'plan':2})
        self.assertEqual(result['metrics']['repairs'],1)


if __name__=='__main__':
    unittest.main()
