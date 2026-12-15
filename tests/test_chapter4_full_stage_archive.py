"""拒绝不完整分母、改写token和把CPU场景冒充问答监督。"""
from copy import deepcopy
import unittest

from scripts.audit_chapter4_full_stages import run_case,scenarios
from scripts.verify_chapter4_full_stage_archive import NORMAL,validate_records


class Tokenizer:
    def encode(self,text,**kwargs):return [ord(c) for c in text]
    def apply_chat_template(self,messages,**kwargs):return [1,2,3]


class FullStageArchiveTests(unittest.TestCase):
    def fixtures(self):
        sample={'dataset':'databench','id':'synthetic','split':'train','task':'short','table_id':'t',
            'question':'Synthetic only','reference':'PRIVATE',
            'table':{'headers':['x'],'types':['number'],'rows':[[1],[2]]}}
        records=[];firsts={};tokenizer=Tokenizer()
        for name,(protocol,replies) in scenarios(1).items():
            result=run_case(sample,tokenizer,tokenizer,protocol,replies)
            records.append({'source_index':0,'id':sample['id'],'variant':name,**result})
            if name in NORMAL:
                first=result['history'][0]
                firsts[name,0]={'messages':first['messages'],'teacher_input_token_ids':[1,2,3],'input_token_ids':[1,2,3]}
        return records,[sample],firsts,tokenizer,tokenizer

    def test_complete_records_recompute_twelve_denominators(self):
        groups,calls=validate_records(*self.fixtures())
        self.assertEqual(len(groups),12)
        self.assertTrue(all(g['attempted']==1 for g in groups.values()))
        self.assertGreater(calls,12)

    def test_missing_duplicate_and_tampered_output_are_rejected(self):
        args=self.fixtures()
        for changed in (args[0][:-1],args[0]+[args[0][0]]):
            with self.assertRaises(ValueError):validate_records(changed,*args[1:])
        changed=deepcopy(args[0]);changed[0]['history'][0]['response']['output_token_ids']=[42]
        with self.assertRaises(ValueError):validate_records(changed,*args[1:])

    def test_semantic_or_training_approval_cannot_be_fabricated(self):
        args=self.fixtures()
        for field in ('training_approved','question_semantics_checked'):
            changed=deepcopy(args[0]);changed[0][field]=True
            with self.assertRaises(ValueError):validate_records(changed,*args[1:])
