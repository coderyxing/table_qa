"""用微型本地快照验证官方／镜像／实际文件三方绑定。"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from scripts.verify_model_snapshot import verify


class SnapshotTests(unittest.TestCase):
    def test_metadata_and_complete_are_distinct(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config, weight = b'{}', b'miniature weight'
            (root/'config.json').write_bytes(config)
            manifest = [{'Path':'config.json','Size':2,'Sha256':hashlib.sha256(config).hexdigest()},
                        {'Path':'model.safetensors','Size':len(weight),'Sha256':hashlib.sha256(weight).hexdigest()}]
            (root/'download-manifest.json').write_text(json.dumps(manifest))
            official = {'sha':'pinned','siblings':[
                {'rfilename':'config.json','size':2,'blobId':hashlib.sha1(b'blob 2\0'+config).hexdigest()},
                {'rfilename':'model.safetensors','size':len(weight),'lfs':{'sha256':hashlib.sha256(weight).hexdigest()}}]}
            self.assertFalse(verify(root, official)['files']['model.safetensors']['bytes_verified'])
            with self.assertRaisesRegex(ValueError, 'weight digest'):
                verify(root, official, True)
            (root/'model.safetensors').write_bytes(weight)
            self.assertTrue(verify(root, official, True)['complete'])
            (root/'config.json').write_bytes(b'[]')
            with self.assertRaisesRegex(ValueError, 'Git blob'):
                verify(root, official, True)
            (root/'config.json').write_bytes(config)
            manifest[1]['Sha256'] = 'wrong'
            (root/'download-manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'LFS SHA256'):
                verify(root, official)

    def test_repository_path_cannot_escape(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'download-manifest.json').write_text('[]')
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                verify(root, {'sha':'pinned','siblings':[{'rfilename':'../config.json'}]})
