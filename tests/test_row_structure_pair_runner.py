"""配对入口不能复用旧单组授权，也不能把另一组记录混入当前组。"""
from pathlib import Path
import unittest
from unittest.mock import patch
from scripts.run_row_structure_pair_pilot import run,verify


class RowPairRunnerTests(unittest.TestCase):
    def test_no_bound_pair_authorization_never_reaches_gpu_or_bundle(self):
        with patch('scripts.run_row_structure_pair_pilot.load',return_value={'approved':True}), \
             patch('scripts.run_row_structure_pair_pilot.common') as imported, \
             patch('scripts.run_row_structure_pair_pilot.subprocess.check_output') as gpu:
            with self.assertRaisesRegex(ValueError,'bound pair authorization'):run(Path('.'))
            imported.assert_not_called();gpu.assert_not_called()

    def test_cross_arm_record_is_rejected_before_replay(self):
        proposal={'arm_methods':{'component':{'method':'control'},'row_structure':{'method':'candidate'}},
                  'feedback_version':'same-feedback'}
        wrong={'arm':'row_structure','plan_variant':'row_structure','method':{'method':'candidate'},
               'feedback_version':'same-feedback'}
        with patch('scripts.run_row_structure_pair_pilot.common',return_value=({},proposal,[])), \
             patch('scripts.run_row_structure_pair_pilot.load',return_value=wrong):
            with self.assertRaisesRegex(ValueError,'Arm/configuration changed'):
                verify(Path('.'),{},synthetic=True)

    def test_feedback_version_mismatch_is_rejected(self):
        proposal={'arm_methods':{'component':{'method':'control'},'row_structure':{'method':'candidate'}},
                  'feedback_version':'new-feedback'}
        record={'arm':'component','plan_variant':'component','method':{'method':'control'},'feedback_version':'old-feedback'}
        with patch('scripts.run_row_structure_pair_pilot.common',return_value=({},proposal,[])), \
             patch('scripts.run_row_structure_pair_pilot.load',return_value=record):
            with self.assertRaisesRegex(ValueError,'Arm/configuration changed'):
                verify(Path('.'),{},synthetic=True)


if __name__=='__main__':unittest.main()
