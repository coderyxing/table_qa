"""真实批量入口的标题来源闭环、路径隔离和执行中篡改拒绝。"""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.run_r2_training_pilot import pipeline
from tableqa.data import example
from tableqa.models import ReplayModel
from tableqa.wikitq_context import OFFICIAL_COMMIT,OFFICIAL_REPOSITORY


class PageTitleRuntimeTests(unittest.TestCase):
    def fixture(self,root):
        raw=b'{"title":"Official event","tableIndex":0}'
        p=root/'metadata/page/203-page/1.json';p.parent.mkdir(parents=True);p.write_bytes(raw)
        registry={'repository':OFFICIAL_REPOSITORY,'commit':OFFICIAL_COMMIT,'files':{
            'page/203-page/1.json':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}}
        path=root/'registry.json';path.write_text(json.dumps(registry))
        proposal={'method':'wikitq-page-title-train-pilot-v1','groups':{'wikitq':{}},
            'page_title_context':{'metadata_root':'metadata','registry':'registry.json',
            'registry_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}}
        sample=example('wikitq','train','fixture','csv/203-csv/1.csv',['N'],[['A']],'Which?', ['GOLD_SECRET'])
        return proposal,sample

    def test_actual_pipeline_uses_title_in_both_stages(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);proposal,sample=self.fixture(root);prepare,answer,cfg=pipeline(proposal,root)
            p=prepare(sample,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg)
            q=answer(sample,p,ReplayModel([{'answer':['A']}]),cfg)
            self.assertEqual(q['status'],'ok')
            self.assertIn('Official event',str(p['generation_trace'][0]['messages']))
            self.assertIn('Official event',str(q['initial_messages']))
            self.assertNotIn('GOLD_SECRET',str(q['initial_messages']))
            self.assertFalse(q['teacher_chain_approved'])

    def test_registry_and_metadata_changes_are_rejected_before_qa(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);proposal,sample=self.fixture(root);prepare,answer,cfg=pipeline(proposal,root)
            p=prepare(sample,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg)
            metadata=root/'metadata/page/203-page/1.json';raw=metadata.read_bytes();metadata.write_bytes(raw+b' ')
            with self.assertRaises(ValueError):answer(sample,p,None,cfg)
            metadata.write_bytes(raw);registry=root/'registry.json';registry.write_bytes(registry.read_bytes()+b' ')
            with self.assertRaises(ValueError):answer(sample,p,None,cfg)

    def test_root_required_and_context_cannot_escape_arm(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);proposal,_=self.fixture(root)
            with self.assertRaises(ValueError):pipeline(proposal)
            proposal['page_title_context']['metadata_root']='../outside'
            with self.assertRaises(ValueError):pipeline(proposal,root)
