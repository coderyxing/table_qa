"""固定计划入口的授权、禁止重启和冻结输入绑定；不加载GPU模型。"""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.run_execution_receipt import inputs, run
from tableqa.data import digest


class ReceiptEntryTests(unittest.TestCase):
    def test_missing_authorization_stops_before_gpu_inspection(self):
        with tempfile.TemporaryDirectory() as tmp, patch('scripts.run_execution_receipt.inputs', return_value=({}, [])), \
                patch('scripts.run_execution_receipt.subprocess.check_output') as gpu:
            with self.assertRaises(FileNotFoundError):
                run(Path(tmp))
            gpu.assert_not_called()

    def test_approval_for_another_proposal_stops_before_gpu_inspection(self):
        with tempfile.TemporaryDirectory() as tmp, patch('scripts.run_execution_receipt.inputs',
                return_value=({'proposal_hash': 'current'}, [])), \
                patch('scripts.run_execution_receipt.subprocess.check_output') as gpu:
            root = Path(tmp)
            (root/'authorization.json').write_text(json.dumps({'approved': True, 'proposal_hash': 'old'}))
            with self.assertRaisesRegex(ValueError, 'exact new GPU authorization'):
                run(root)
            gpu.assert_not_called()

    def test_existing_results_cannot_be_restarted_even_with_matching_approval(self):
        with tempfile.TemporaryDirectory() as tmp, patch('scripts.run_execution_receipt.inputs',
                return_value=({'proposal_hash': 'current'}, [])), \
                patch('scripts.run_execution_receipt.subprocess.check_output') as gpu:
            root = Path(tmp)
            (root/'authorization.json').write_text(json.dumps({'approved': True, 'proposal_hash': 'current'}))
            (root/'results').mkdir()
            with self.assertRaisesRegex(ValueError, 'restart'):
                run(root)
            gpu.assert_not_called()

    def test_case_edit_fails_before_any_model_or_source_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proposal = {'cases_hash': digest([{'id': 'original'}])}
            proposal['proposal_hash'] = digest(proposal)
            (root/'proposal.json').write_text(json.dumps(proposal))
            (root/'cases.json').write_text(json.dumps([{'id': 'changed'}]))
            with self.assertRaisesRegex(ValueError, 'Frozen proposal/cases changed'):
                inputs(root)

    def test_proposal_edit_fails_before_any_model_or_source_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proposal = {'cases_hash': digest([])}
            proposal['proposal_hash'] = digest(proposal)
            proposal['max_new_calls'] = 999
            (root/'proposal.json').write_text(json.dumps(proposal))
            (root/'cases.json').write_text('[]')
            with self.assertRaisesRegex(ValueError, 'Frozen proposal/cases changed'):
                inputs(root)


if __name__ == '__main__':
    unittest.main()
