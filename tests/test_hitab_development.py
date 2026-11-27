"""HiTab开发入口的真实阶段衔接与权重绑定失败检查。"""
import hashlib
import tempfile
from pathlib import Path
import unittest

from tests import test_hitab as fixtures
from scripts.run_hitab_development import model_identity, infer
from scripts.run_accuracy_study import source_hash
from scripts.run_representation_study import save, load, filename
from tableqa.data import digest, write_jsonl


class HiTabDevelopmentTests(unittest.TestCase):
    def test_official_weight_and_git_blob_bytes_are_actually_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);content=b'weights';small=b'{}'
            (folder/'model.safetensors').write_bytes(content)
            (folder/'config.json').write_bytes(small)
            metadata={'sha':'fixed','siblings':[
                {'rfilename':'model.safetensors','size':len(content),
                 'lfs':{'sha256':hashlib.sha256(content).hexdigest()}},
                {'rfilename':'config.json','size':2,
                 'blobId':hashlib.sha1(b'blob 2\0'+small).hexdigest()}]}
            self.assertEqual(len(model_identity(folder,metadata)['files']),2)
            (folder/'model.safetensors').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'SHA'):model_identity(folder,metadata)

    def test_plan_and_both_qa_arms_and_resume_bindings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);sample=fixtures.HiTabAdapterTests().sample()
            protocol={'source_hash':source_hash(),'samples_hash':digest([sample]),
                'models':{'teacher':{'backend':'replay','responses':[{'ready':True},
                    {'operations':[{'op':'Generate_key_rows_abstract'}]}]},
                    'qa':{'backend':'replay','responses':[{'ready':True},{'answer':[2]}]}},
                'model_identity':{'teacher':{'files':{}},'qa':{'files':{}}}}
            save(root/'protocol.json',protocol);write_jsonl(root/'samples.jsonl',[sample])
            for stage in ['plan','chain','direct']:infer(root,stage)
            name=filename(0,sample)
            self.assertEqual(load(root/'chain'/name)['value']['status'],'ok')
            self.assertEqual(load(root/'direct'/name)['value']['metrics']['model_calls'],1)
            infer(root,'plan')
            write_jsonl(root/'samples.jsonl',[dict(sample,question='Changed')])
            with self.assertRaisesRegex(ValueError,'samples changed'):infer(root,'chain')


if __name__=='__main__':unittest.main()
