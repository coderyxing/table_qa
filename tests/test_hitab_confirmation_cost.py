"""确认成本只统计实际生成token，拒绝和未知中断分别标记。"""
import unittest
from scripts.audit_hitab_confirmation_cost import stage_cost


class ConfirmationCostTests(unittest.TestCase):
    def test_shared_teacher_stage_and_budget_rejection_accounting(self):
        rows=[{'generation_trace':[{'response':{'input_tokens':30,'output_tokens':8}},
               {'response':None,'error':'ContextLimitError: rejected'}],
               'metrics':{'model_seconds':2.,'qa':{'model_seconds':1.}}}]
        result=stage_cost(rows)
        self.assertEqual(result['request_attempts'],2)
        self.assertEqual(result['returned_generations'],1)
        self.assertEqual(result['pre_generation_budget_rejections'],1)
        self.assertEqual(result['generated_input_tokens'],30)
        self.assertEqual(result['model_call_seconds'],2.)
        self.assertEqual(stage_cost(rows,qa=True)['model_call_seconds'],1.)
        rows[0]['generation_trace'].append({'response':None,'error':'RuntimeError: interrupted'})
        self.assertFalse(stage_cost(rows)['complete_generation_token_accounting'])


if __name__=='__main__':unittest.main()
