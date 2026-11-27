"""R2消息恢复保留显式来源ID、单任务读出和未开放扩展的边界。"""
from copy import deepcopy
import json
import unittest
from tableqa.r2_messages import plan_messages,qa_messages
from tableqa.component_runtime import predict_component_candidate
from tableqa.models import ReplayModel
from tableqa.core import ExecutionError
from tests.test_component_messages import sample
from tests.test_component_chain import chain


class R2MessageTests(unittest.TestCase):
    def test_explicit_ids_and_hidden_reference_isolation(self):
        s=sample();dirty=deepcopy(s);dirty.update(reference='SECRET',highlighted_cells=[[99,99]])
        messages=plan_messages(s);self.assertEqual(messages,plan_messages(dirty))
        state=json.loads(messages[1]['content'])['state']
        self.assertEqual(state['columns'],['c0','c1','c2'])
        self.assertEqual(state['row_ids'],['r0','r1','r2'])
        self.assertEqual(state['original_headers']['c1'],'Record')
        self.assertIn('Never guess a numeric conversion',messages[0]['content'])

    def test_scalar_chain_qa_is_single_task_and_actual_state(self):
        plan=[{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'A'},
              {'op':'Generate_key_rows_abstract'}]
        messages,trace=qa_messages(sample(),plan)
        self.assertNotIn('task=short',messages[0]['content'])
        self.assertEqual(json.loads(messages[1]['content'])['evidence']['rows'][0]['values'],['A','8–3','x'])
        result=predict_component_candidate(sample(),ReplayModel([{'operations':plan}]),
                  ReplayModel([{'answer':'Synthetic.'}]),plan_variant='r2_compatible')
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['plan_variant'],'r2_compatible')

    def test_undeclared_component_not_silently_executed(self):
        with self.assertRaises(ExecutionError):qa_messages(sample(),chain())

    def test_dataset_and_task_scope_are_explicit(self):
        for field,value in [('dataset','other'),('task','verification')]:
            s=sample();s[field]=value
            with self.assertRaises(ValueError):plan_messages(s)
            with self.assertRaises(ValueError):qa_messages(s,[{'op':'Generate_key_rows_abstract'}])

    def test_repair_preserves_explicit_state_and_shares_budget_with_qa(self):
        bad=[{'op':'Delete_unrelated_column','keep_columns':['c0']},
             {'op':'Select_key_rows','mode':'filter','column':'c1','cmp':'eq','value':'8–3'},
             {'op':'Generate_key_rows_abstract'}]
        good=[{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'A'},
              {'op':'Generate_key_rows_abstract'}]
        result=predict_component_candidate(sample(),ReplayModel([{'operations':bad},{'operations':good}]),
                  ReplayModel([{'answer':[]},{'answer':'must not be called'}]),plan_variant='r2_compatible')
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['metrics']['phase_calls'],{'plan':2,'qa':1})
        first,second=result['generation_trace'][:2]
        a=json.loads(first['messages'][1]['content']);b=json.loads(second['messages'][1]['content'])
        self.assertEqual(b.pop('repair_feedback'),{'code':'DEPENDENCY','step':0})
        self.assertEqual(a,b)

    def test_initial_context_overflow_preserves_failure_without_generation(self):
        class Oversized:
            def apply_chat_template(self,*args,**kwargs):return range(3585)
        result=predict_component_candidate(sample(),ReplayModel([]),ReplayModel([]),
                    tokenizers={'plan':Oversized()},plan_variant='r2_compatible')
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['failure']['type'],'ContextLimitError')
        self.assertEqual(result['metrics']['model_calls'],0)
        self.assertEqual(result['metrics']['repairs'],0)
        self.assertEqual(result['generation_trace'],[])
        self.assertFalse(result['training_approved'])

    def test_qa_overflow_keeps_executed_plan_and_does_not_fallback(self):
        class Oversized:
            def apply_chat_template(self,*args,**kwargs):return range(3585)
        plan=[{'op':'Generate_key_rows_abstract'}]
        result=predict_component_candidate(sample(),ReplayModel([{'operations':plan}]),ReplayModel([]),
                    tokenizers={'qa':Oversized()},plan_variant='r2_compatible')
        self.assertEqual(result['status'],'failed')
        self.assertIsNone(result['answer'])
        self.assertEqual(result['operations'],plan)
        self.assertTrue(result['execution_trace'])
        self.assertEqual(result['metrics']['phase_calls'],{'plan':1})
        self.assertEqual(result['metrics']['input_context_overflow'],1)

    def test_backend_failure_has_unknown_tokens_and_is_not_retried(self):
        class FailedBackend(ReplayModel):
            def generate(self,messages):raise RuntimeError('synthetic backend failure')
        result=predict_component_candidate(sample(),FailedBackend([]),ReplayModel([]),
                                           plan_variant='r2_compatible')
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['failure']['type'],'RuntimeError')
        self.assertEqual(result['metrics']['model_calls'],1)
        self.assertEqual(result['metrics']['repairs'],0)
        self.assertIsNone(result['metrics']['input_tokens'])
        self.assertIsNone(result['metrics']['output_tokens'])
        self.assertIsNone(result['generation_trace'][0]['response'])


if __name__=='__main__':unittest.main()
