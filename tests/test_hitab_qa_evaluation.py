"""HiTab评测门槛：链为唯一主选择，成本区分拒绝和真实生成。"""
import math
import unittest
from scripts.evaluate_hitab_qa import choose_checkpoint, qa_cost


class HiTabQAEvaluationTests(unittest.TestCase):
    def test_checkpoint_primary_and_ties_are_registered_before_evaluation(self):
        self.assertEqual(choose_checkpoint({32:.4,64:.6}),64)
        self.assertEqual(choose_checkpoint({64:.6,32:.6}),32)
        with self.assertRaisesRegex(ValueError,'Both registered'):
            choose_checkpoint({32:.6})
        for invalid in [float('nan'),float('inf'),-.1,1.1]:
            with self.assertRaisesRegex(ValueError,'Finite primary'):
                choose_checkpoint({32:.6,64:invalid})

    def test_budget_rejection_has_no_generated_response_and_unknown_failures_flagged(self):
        rows=[{'generation_trace':[
            {'response':{'input_tokens':20,'output_tokens':4}},
            {'response':None,'error':'ContextLimitError: over limit'}],
            'metrics':{'qa':{'model_seconds':1.2}}}]
        cost=qa_cost(rows)
        self.assertEqual(cost['request_attempts'],2)
        self.assertEqual(cost['generated_responses'],1)
        self.assertEqual(cost['pre_generation_budget_rejections'],1)
        self.assertEqual(cost['generated_input_tokens'],20)
        self.assertTrue(cost['complete_generation_token_accounting'])
        rows[0]['generation_trace'].append({'response':None,'error':'RuntimeError: interrupted'})
        self.assertFalse(qa_cost(rows)['complete_generation_token_accounting'])
        self.assertEqual(qa_cost(rows)['other_backend_failures'],1)


if __name__=='__main__':unittest.main()
