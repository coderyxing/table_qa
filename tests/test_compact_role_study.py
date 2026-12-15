"""配对协议的身份／模型／范围不可只改一层哈希后被接受。"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.run_compact_role_pair import bootstrap, METHOD, SEED, ARMS, sha
from tableqa.data import digest
from tableqa.role_pipeline import METHOD as EXPANDED, COMPACT_METHOD


class CompactRoleStudyTests(unittest.TestCase):
    def write(self,path,value):
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(value),encoding='utf-8')

    def fixture(self,root):
        samples=[{'id':str(i)} for i in range(100)];arms={}
        for arm,method in zip(ARMS,(EXPANDED,COMPACT_METHOD)):
            value={'method':method,'samples_hash':digest(samples),'max_attempts':400,'questions':100,
                   'one_shared_repair':True,'weight_training':False,'dev_confirmation_test':False,
                   'automatic_adoption':False,'selection_seed':SEED,
                   'teacher':{'model':'teacher'},'qa':{'model':'qa'},'model_files':{},
                   'qa_adapter_hash':'fixed','source_manifest_hash':'same'}
            if arm=='compact_ranges':value['declaration_protocol']=arm
            value['protocol_hash']=digest(value);arms[arm]=value['protocol_hash']
            self.write(root/arm/'protocol.json',value);self.write(root/arm/'samples.json',samples)
        (root/'registration.md').write_text('Registered before results',encoding='utf-8')
        master={'method':METHOD,'arms':arms,'samples_hash':digest(samples),'same_sources':100,
                'max_attempts':800,'selection_seed':SEED,'weight_training':False,
                'dev_confirmation_test':False,'automatic_adoption':False,
                'registration_sha256':sha(root/'registration.md')}
        master['protocol_hash']=digest(master);self.write(root/'paired-protocol.json',master)

    def test_pair_rejects_model_change_even_when_both_manifest_hashes_are_recomputed(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);self.fixture(root);bootstrap(root)
            path=root/'compact_ranges/protocol.json';arm=json.loads(path.read_text())
            arm['qa']['model']='different';arm.pop('protocol_hash');arm['protocol_hash']=digest(arm);self.write(path,arm)
            path=root/'paired-protocol.json';master=json.loads(path.read_text());master.pop('protocol_hash')
            master['arms']['compact_ranges']=arm['protocol_hash'];master['protocol_hash']=digest(master)
            self.write(path,master)
            with self.assertRaises(ValueError):bootstrap(root)

    def test_pair_rejects_missing_or_different_source_rows(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);self.fixture(root)
            self.write(root/'compact_ranges/samples.json',[{'id':'changed'}]*100)
            with self.assertRaises(ValueError):bootstrap(root)
