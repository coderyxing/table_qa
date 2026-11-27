"""检查 HiTab 的真实调用路径、层次信息、监督隔离及共享修复预算。"""
import json
import unittest

from tests import test_hitab as fixtures
from scripts.run_accuracy_study import cfg
from tableqa.hitab_pipeline import prepare, answer
from tableqa.models import ReplayModel


class HiTabPipelineTests(unittest.TestCase):
    def test_actual_plan_and_qa_messages_preserve_structure_without_targets(self):
        sample = fixtures.HiTabAdapterTests().sample()
        ops = {'operations': [
            {'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c0',
             'cmp': 'eq', 'value': '2021', 'type': 'text'},
            {'op': 'Generate_key_rows_abstract'}]}
        prep = prepare(sample, ReplayModel([ops]), cfg())
        self.assertEqual(prep['status'], 'prepared')
        pred = answer(sample, prep, ReplayModel([{'answer': [0]}]), cfg())
        self.assertEqual(pred['status'], 'ok')
        payload = json.loads(pred['initial_messages'][1]['content'])
        self.assertEqual(len(payload['evidence']['rows']), 1)
        self.assertEqual(payload['hierarchical_structure']['merged_regions'][0]['anchor_value'], 2)
        visible = str(prep['generation_trace']) + str(pred['initial_messages'])
        for secret in ['ANSWER_SECRET', 'TARGET_SECRET', '[ANSWER]']:
            self.assertNotIn(secret, visible)
        self.assertEqual(pred['metrics']['model_calls'], 2)

    def test_failed_plan_uses_budget_and_invalid_qa_does_not_get_extra_retry(self):
        sample = fixtures.HiTabAdapterTests().sample()
        prep = prepare(sample, ReplayModel(['{}', {'operations': [
            {'op': 'Generate_key_rows_abstract'}]}]), cfg())
        self.assertEqual(prep['status'], 'prepared')
        pred = answer(sample, prep, ReplayModel([{'answer': 'wrong type'}]), cfg())
        self.assertEqual(pred['status'], 'failed')
        self.assertEqual(pred['metrics']['repairs'], 1)
        self.assertEqual(pred['metrics']['qa']['model_calls'], 1)


if __name__ == '__main__':
    unittest.main()
