"""阶段租约保护；模型调用替身只用于并发控制，不代表GPU验收。"""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts.run_clause_collection import run


class ClauseStageTests(unittest.TestCase):
    def test_success_releases_stage_lease(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);args=SimpleNamespace(root=root,phase='teacher',limit=1)
            fake=SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:False))
            with patch.dict('sys.modules',{'torch':fake}),patch('scripts.run_clause_collection._run') as backend:
                run(args);backend.assert_called_once_with(args)
            self.assertFalse((root/'active-stage.json').exists())

    def test_failure_preserves_lease_and_next_stage_cannot_overlap(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);args=SimpleNamespace(root=root,phase='teacher',limit=1)
            fake=SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:False))
            with patch.dict('sys.modules',{'torch':fake}),patch('scripts.run_clause_collection._run',side_effect=ValueError('fixture failed')):
                with self.assertRaisesRegex(ValueError,'fixture failed'):run(args)
            self.assertTrue((root/'active-stage.json').exists())
            with patch('scripts.run_clause_collection._run') as backend:
                with self.assertRaises(FileExistsError):run(SimpleNamespace(root=root,phase='qa',limit=1))
                backend.assert_not_called()


if __name__=='__main__':unittest.main()
