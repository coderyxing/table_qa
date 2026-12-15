"""规模对照的冻结身份保护：配置变化也必须使同路径适配器失效。"""
import tempfile
import unittest
from pathlib import Path

from scripts.run_matched_qa_scale import adapter_identity, checked
from scripts.run_qa_model_scale import sha
from scripts.run_representation_study import save
from scripts.train_accuracy_qa import adapter_hash


class MatchedScaleIdentityTest(unittest.TestCase):
    def test_existing_project_identity_and_config_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'adapter_config.json').write_text('{"r":32}')
            (root/'adapter_model.safetensors').write_bytes(b'fixed-weight-fixture')
            identity = adapter_identity(root)
            self.assertEqual(identity, adapter_hash(str(root)))
            self.assertNotEqual(identity, sha(root/'adapter_model.safetensors'))
            (root/'adapter_config.json').write_text('{"r":64}')
            self.assertNotEqual(identity, adapter_identity(root))

    def test_frozen_payload_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            save(root/'scope.json', {'training_started':False})
            save(root/'payload-manifest.json', {'scope.json':sha(root/'scope.json')})
            self.assertFalse(checked(root)['training_started'])
            save(root/'scope.json', {'training_started':True})
            with self.assertRaisesRegex(ValueError, 'Frozen payload changed'):
                checked(root)


if __name__ == '__main__':
    unittest.main()
