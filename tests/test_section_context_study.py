"""章节单因素对照必须在加载模型前拒绝输入或权重变更。"""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from scripts import run_section_context_study as entry
from scripts.run_representation_study import save


class SectionContextStudyTests(unittest.TestCase):
    def test_frozen_context_and_actual_adapter_are_bound(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);adapter=root/'adapter';adapter.mkdir()
            save(adapter/'adapter_config.json',{'fixture':True})
            (adapter/'adapter_model.safetensors').write_bytes(b'fixture')
            save(root/'sections.json',{'q':'Domestic acts'})
            save(root/'protocol.json',{'source_hash':'frozen','entry_sha256':entry.sha(entry.__file__),
                'module_sha256':'module','files':{'sections.json':entry.sha(root/'sections.json')},
                'qa_model':{'adapter':str(adapter)},'adapter_identity':entry.adapter_identity(adapter)})
            original=entry.sha
            def fixture_sha(path):
                return 'module' if Path(path).name=='context_study.py' else original(path)
            with patch.object(entry,'source_hash',return_value='frozen'),patch.object(entry,'sha',side_effect=fixture_sha):
                entry.check(root)
                (adapter/'adapter_model.safetensors').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError,'weights changed'):entry.check(root)
                (adapter/'adapter_model.safetensors').write_bytes(b'fixture')
                save(root/'sections.json',{'q':'Different context'})
                with self.assertRaisesRegex(ValueError,'input changed'):entry.check(root)
