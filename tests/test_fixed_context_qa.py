"""固定计划输入不冒充新教师调用，QA沿用剩余共享预算。"""
import unittest

from tableqa.fixed_context_qa import run_fixed_qa
from tableqa.models import ReplayModel
from tests.test_component_context import sample, plan


class FixedContextQATests(unittest.TestCase):
    def test_only_qa_is_counted_as_new_generation(self):
        result = run_fixed_qa(sample(), plan(), ReplayModel([{'answer': 'Synthetic 19–7.'}]), plan_repairs_used=0)
        self.assertEqual(result['new_model_calls'], 1)
        self.assertEqual(result['new_teacher_calls'], 0)
        self.assertEqual(len(result['qa_generation_trace']), 1)
        self.assertTrue(all(e['phase'] == 'qa' for e in result['qa_generation_trace']))
        self.assertIsNone(result['new_input_tokens'])
        self.assertFalse(result['training_approved'])

    def test_unspent_budget_allows_one_qa_repair_without_replanning(self):
        result = run_fixed_qa(sample(), plan(), ReplayModel([{'answer': []}, {'answer': 'Synthetic.'}]), plan_repairs_used=0)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['new_model_calls'], 2)
        self.assertEqual(result['new_repairs'], 1)
        self.assertEqual(result['new_teacher_calls'], 0)

    def test_previously_spent_repair_forbids_second_qa_call(self):
        result = run_fixed_qa(sample(), plan(), ReplayModel([{'answer': []}, {'answer': 'must not be called'}]), plan_repairs_used=1)
        self.assertEqual(result['status'], 'failed')
        self.assertIsNone(result['answer'])
        self.assertEqual(result['new_model_calls'], 1)
        self.assertEqual(result['new_repairs'], 0)

    def test_context_limit_does_not_call_qa_or_truncate(self):
        class Oversized:
            def apply_chat_template(self, *args, **kwargs):
                return range(3585)
        result = run_fixed_qa(sample(), plan(), ReplayModel([]), plan_repairs_used=0, tokenizer=Oversized())
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['failure']['type'], 'ContextLimitError')
        self.assertEqual(result['new_model_calls'], 0)
        self.assertEqual(result['new_input_tokens'], 0)


if __name__ == '__main__':
    unittest.main()
