"""规模对照禁止悄悄改变冻结数据或底座字节。"""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts import run_qa_model_scale as entry


class ModelScaleTests(unittest.TestCase):
    def test_input_and_actual_weight_changes_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); model = root/'base'; model.mkdir()
            (model/'weight').write_bytes(b'original')
            (root/'train-config.json').write_text(json.dumps({'model':str(model)}))
            p = {'source_hash':'frozen','entry_sha256':entry.sha(entry.__file__),
                 'helper_sha256':entry.sha(Path(entry.__file__).with_name('evaluate_accuracy_qa_pipeline.py')),
                 'files':{'train-config.json':entry.sha(root/'train-config.json')},
                 'model_verification':{'files':{'weight':{'sha256':entry.sha(model/'weight')}}}}
            (root/'protocol.json').write_text(json.dumps(p))
            with patch.object(entry,'source_hash',return_value='frozen'):
                entry.check(root)
                (model/'weight').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError,'Base model changed'):
                    entry.check(root)
                (model/'weight').write_bytes(b'original')
                (root/'train-config.json').write_text('{}')
                with self.assertRaisesRegex(ValueError,'Frozen input changed'):
                    entry.check(root)
