"""评测必须拒绝变更输入和未完成训练，不能只检查权重路径存在。"""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts import evaluate_paired_qa as entry


class PairedQAEvaluationTests(unittest.TestCase):
    def test_frozen_input_mutation_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); ev = root/'evaluation'; ev.mkdir()
            (ev/'samples.jsonl').write_text('fixture')
            (ev/'inputs.json').write_text(json.dumps({'source_hash': 'fixed',
                'entry_sha256': entry.sha(Path(entry.__file__)),
                'helper_sha256': entry.sha(entry.HELPER),
                'files': {'samples.jsonl': entry.sha(ev/'samples.jsonl')}}))
            with patch.object(entry, 'source_hash', return_value='fixed'):
                entry.frozen_inputs(root)
                (ev/'samples.jsonl').write_text('changed')
                with self.assertRaisesRegex(ValueError, 'input changed'):
                    entry.frozen_inputs(root)

    def test_training_state_must_be_terminal_before_weight_loading(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'training-protocol.json').write_text(json.dumps({'source_hash':'fixed','files':{}}))
            (root/'training-status.json').write_text(json.dumps({'state':'training'}))
            with patch.object(entry, 'source_hash', return_value='fixed'):
                with self.assertRaisesRegex(ValueError, 'not completed'):
                    entry.verify_training(root)
