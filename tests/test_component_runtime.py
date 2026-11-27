"""回放闭环不是模型评测；验证预算、JSON歧义和参考隔离。"""
import json
import unittest
from tableqa.component_runtime import predict_component_candidate, strict_object
from tableqa.core import ExecutionError
from tableqa.models import ReplayModel
from tests.test_component_chain import chain
from tests.test_component_messages import sample


class ComponentRuntimeTests(unittest.TestCase):
    def test_valid_replay_executes_plan_then_qa_without_a_model_accuracy_claim(self):
        result=predict_component_candidate(sample(),ReplayModel([{'operations':chain()}]),
            ReplayModel([{'answer':'The displayed seasons total 19 wins and 7 losses.'}]))
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['metrics']['model_calls'],2)
        self.assertEqual(result['metrics']['repairs'],0)
        self.assertIsNone(result['metrics']['input_tokens'])
        self.assertEqual(result['execution_trace'][2]['after']['rows'],[{'wins':19,'losses':7}])
        self.assertFalse(result['training_approved'])

    def test_plan_and_qa_share_one_repair_and_preserve_failed_denominator(self):
        teacher=ReplayModel([{'answer':'wrong stage'},{'operations':chain()}])
        result=predict_component_candidate(sample(),teacher,ReplayModel([{'answer':[]},{'answer':'must not be called'}]))
        self.assertEqual(result['status'],'failed')
        self.assertIsNone(result['answer'])
        self.assertEqual(result['metrics']['model_calls'],3)
        self.assertEqual(result['metrics']['repairs'],1)
        repair=result['generation_trace'][1]['messages']
        self.assertEqual(len(repair),2)
        self.assertNotIn('wrong stage',json.dumps(repair))

    def test_qa_repair_does_not_replan_and_never_converts_list_to_text(self):
        result=predict_component_candidate(sample(),ReplayModel([{'operations':chain()}]),
            ReplayModel([{'answer':[]},{'answer':'19 wins, 7 losses.'}]))
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['metrics']['phase_calls'],{'plan':1,'qa':2})

    def test_duplicate_or_nonfinite_json_rejected_at_every_depth(self):
        for text in ['{"x":1,"x":2}','{"operations":[{"op":"a","op":"b"}]}',
                     '{"x":NaN}','{"x":Infinity}','{"x":1e999}','{} trailing']:
            with self.subTest(text=text),self.assertRaises((ExecutionError,ValueError)):
                strict_object(text)

    def test_hidden_reference_does_not_reach_either_stage(self):
        s=sample();s['reference']='HIDDEN_REFERENCE_19472011';s['highlighted_cells']=[[12,1]]
        result=predict_component_candidate(s,ReplayModel([{'operations':chain()}]),ReplayModel([{'answer':'Example.'}]))
        self.assertNotIn(s['reference'],json.dumps(result['generation_trace']))

    def test_qa_overflow_is_retained_before_any_qa_backend_call(self):
        class LongTokenizer:
            def apply_chat_template(self,*args,**kwargs):return list(range(3585))
        result=predict_component_candidate(sample(),ReplayModel([{'operations':chain()}]),
            ReplayModel([{'answer':'must not be generated'}]),tokenizers={'qa':LongTokenizer()})
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['failure']['type'],'ContextLimitError')
        self.assertEqual(result['failure']['input_tokens'],3585)
        self.assertEqual(result['metrics']['model_calls'],1)
        self.assertEqual(result['metrics']['phase_calls'],{'plan':1})
        self.assertEqual(result['metrics']['repairs'],0)

    def test_repair_overflow_does_not_call_backend_again(self):
        class BoundaryTokenizer:
            def apply_chat_template(self,messages,**kwargs):
                return list(range(3585 if 'repair_feedback' in messages[1]['content'] else 3584))
        result=predict_component_candidate(sample(),ReplayModel([{'operations':chain()}]),
            ReplayModel([{'answer':[]},{'answer':'must not be generated'}]),tokenizers={'qa':BoundaryTokenizer()})
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['metrics']['phase_calls'],{'plan':1,'qa':1})
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertEqual(result['metrics']['input_context_overflow'],1)

    def test_real_backend_cannot_bypass_tokenizer_and_generation_budget(self):
        class Backend:
            def generate(self,messages):raise AssertionError('Backend must not run')
        result=predict_component_candidate(sample(),Backend(),Backend())
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['metrics']['model_calls'],0)
        self.assertIn('explicit stage tokenizer',result['failure']['message'])


if __name__=='__main__':unittest.main()
