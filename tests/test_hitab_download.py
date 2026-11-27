"""官方数据内容需匹配Git对象，test清单和重复文件均拒绝。"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from scripts.download_hitab import verify_bytes, download


class HiTabDownloadTests(unittest.TestCase):
    def test_git_object_digest_includes_size_header(self):
        content=b'fixture';blob=hashlib.sha1(b'blob 7\0fixture').hexdigest()
        self.assertEqual(verify_bytes(content,{'path':'fixture','size':7,'git_blob':blob})['git_blob'],blob)
        with self.assertRaisesRegex(ValueError,'mismatch'):
            verify_bytes(b'changed',{'path':'fixture','size':7,'git_blob':blob})

    def test_test_questions_not_in_download_allowlist(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'download-manifest.json').write_text(json.dumps({'repository':'microsoft/HiTab',
                'commit':'a'*40,'files':[{'path':'data/test_samples.jsonl'}]}))
            with self.assertRaisesRegex(ValueError,'only the fixed'):
                download(root)
