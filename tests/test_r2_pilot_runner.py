"""恢复版R2入口：授权和冻结数据不匹配时，必须在模型加载前停止。"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import run_r2_restored_train_pilot as runner


class RestoredPilotTests(unittest.TestCase):
    def test_unbound_authorization_does_not_reach_source_or_gpu(self):
        with patch.object(runner, 'load', return_value={'approved': True}), \
             patch.object(runner, 'common') as source, \
             patch.object(runner.subprocess, 'check_output') as gpu:
            with self.assertRaisesRegex(ValueError, 'authorization'):
                runner.run(Path('.'))
            source.assert_not_called()
            gpu.assert_not_called()

    def test_changed_source_stops_before_import(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            runner.save(root / 'pilot_common.py', {'changed': True})
            manifest = {'pilot_common.py': '0' * 64}
            runner.save(root / 'input-manifest.json', manifest)
            identity = hashlib.sha256(json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            runner.save(root / 'freeze.json', {'input_manifest_hash': identity})
            with patch.object(runner.runpy, 'run_path') as imported:
                with self.assertRaisesRegex(ValueError, 'Frozen file changed'):
                    runner.common(root)
                imported.assert_not_called()

    def test_mixed_method_is_rejected_before_replay_report(self):
        proposal = {'method': {'name': 'restored'}, 'feedback_version': 'v2', 'plan_variant':'r2_compatible'}
        record = {'plan_variant': 'component', 'method': proposal['method'], 'feedback_version': 'v2'}
        with patch.object(runner, 'common', return_value=({}, proposal, [])), \
             patch.object(runner, 'load', return_value=record), \
             patch.object(runner, 'save') as saved:
            with self.assertRaisesRegex(ValueError, 'Mixed restored-R2'):
                runner.verify(Path('.'), {})
            saved.assert_not_called()

    def test_unknown_variant_is_not_imported_from_untrusted_text(self):
        with self.assertRaisesRegex(ValueError, 'Unknown frozen'):
            runner.message_api('arbitrary.module')


if __name__ == '__main__':
    unittest.main()
