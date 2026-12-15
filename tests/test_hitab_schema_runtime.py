"""实际批量入口分派及新增预算仅对独立HiTab方法生效。"""
import unittest
from scripts.run_r2_training_pilot import pipeline,attempt_limit
from tableqa.models import ReplayModel
from tests import test_hitab as fixtures


class RuntimeTests(unittest.TestCase):
    def test_three_actual_pipeline_routes_and_budget(self):
        sample=fixtures.HiTabAdapterTests().sample()
        finish={'operations':[{'op':'Generate_key_rows_abstract'}]}
        project={'operations':[{'op':'Delete_unrelated_column','keep_columns':['c0','c1','c2','c3','c4']}]}
        for arm in ('original','all_columns','selected'):
            proposal={'method':'hitab-schema-three-arm-train-pilot-v1','variant':arm,'groups':{'hitab':{}}}
            prep,qa,settings=pipeline(proposal)
            p=prep(sample,ReplayModel([finish] if arm=='original' else [project,finish]),settings)
            q=qa(sample,p,ReplayModel([{'answer':[2]}]),settings)
            self.assertEqual(q['status'],'ok')
            self.assertEqual(q['metrics']['model_calls'],2 if arm=='original' else 3)
            self.assertEqual(attempt_limit(proposal),3 if arm=='original' else 4)
        self.assertEqual(attempt_limit({'method':'r2-real-train-pilot-v1'}),3)

    def test_cross_dataset_and_unknown_arm_rejected(self):
        for arm,groups in [('selected',{'wikitq':{}}),('unknown',{'hitab':{}})]:
            with self.assertRaises(ValueError):pipeline({'method':'hitab-schema-three-arm-train-pilot-v1','variant':arm,'groups':groups})

    def test_validation_only_selected_and_original_no_extra_candidate(self):
        for arm in ('original','selected'):
            p={'method':'hitab-schema-independent-validation-v1','variant':arm,'groups':{'hitab':{}}}
            self.assertEqual(attempt_limit(p),3 if arm=='original' else 4)
            self.assertTrue(callable(pipeline(p)[0]))
        with self.assertRaises(ValueError):pipeline({'method':'hitab-schema-independent-validation-v1','variant':'all_columns','groups':{'hitab':{}}})
