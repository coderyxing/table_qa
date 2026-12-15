from copy import deepcopy
import unittest
from tableqa.chapter4_collection import collect,replay,verify_tokens
from tableqa.longtable import Protocol
from tableqa.models import ReplayModel


class Tokenizer:
    def encode(self,text,**kwargs):return [1]*min(len(text),100)
    def apply_chat_template(self,messages,**kwargs):return [1,2,3]


class CollectionTests(unittest.TestCase):
    def test_token_ids_counts_decode_and_missing_ids_are_checked(self):
        import json
        class Codec(Tokenizer):
            def encode(self,text,**kwargs):return [ord(c) for c in text]
            def decode(self,ids,**kwargs):return ''.join(chr(i) for i in ids)
        tok=Codec()
        class Model:
            replies=iter([{'plan':{'filters':[],'by':[],'select':[{'fn':'count'}]}},
                {'result_id':'result','format':'scalar','index':0}])
            def generate(self,messages):
                text=json.dumps(next(self.replies));ids=tok.encode(text)
                return {'text':text,'raw_text':text,'input_token_ids':[1,2,3],
                    'output_token_ids':ids,'input_tokens':3,'output_tokens':len(ids),'cache_hit':False}
        r=collect(self.sample(),Model(),tok,Protocol('L2'))
        self.assertEqual(verify_tokens(r,tok,tok)['returned_responses_verified'],2)
        changed=deepcopy(r);changed['backend_events'][0]['response']['input_token_ids']=[42]
        with self.assertRaises(ValueError):verify_tokens(changed,tok,tok)
        changed=deepcopy(r);del changed['backend_events'][0]['response']['output_token_ids']
        with self.assertRaises(ValueError):verify_tokens(changed,tok,tok)

    def test_all_controlled_stage_paths_replay_and_keep_repair_rights(self):
        from scripts.audit_chapter4_full_stages import scenarios
        records={};s=self.sample();tok=Tokenizer()
        for name,(protocol,replies) in scenarios(1).items():
            r=collect(s,ReplayModel(replies),tok,protocol)
            self.assertEqual(r['prediction']['status'],'ok',name)
            replay(s,r,tok,protocol);records[name]=r
        full=records['L4_probe_repair'];removed=records['L4_no_repair_training_probe_repair']
        self.assertEqual(full['backend_events'],removed['backend_events'])
        self.assertEqual(full['prediction']['metrics']['repairs'],1)
        self.assertEqual(records['L4_no_probe_forced_repair']['prediction']['metrics']['probes'],0)

    def test_backend_context_failure_and_pre_backend_overflow_remain_failures(self):
        from tableqa.models import ContextLimitError
        class Broken:
            def generate(self,messages):raise ContextLimitError(3585,3584)
        s=self.sample();p=Protocol('L2');tok=Tokenizer()
        r=collect(s,Broken(),tok,p)
        self.assertEqual(r['prediction']['status'],'failed')
        self.assertEqual(len(r['backend_events']),1);replay(s,r,tok,p)
        class Oversized(Tokenizer):
            def apply_chat_template(self,messages,**kwargs):return [1]*4000
        r=collect(s,ReplayModel([]),Oversized(),p)
        self.assertEqual(r['backend_events'],[])
        self.assertEqual(r['prediction']['status'],'failed');replay(s,r,Oversized(),p)

    def test_shared_repair_is_not_reset_and_dev_cannot_be_replayed_as_train(self):
        s=self.sample();p=Protocol('L4');tok=Tokenizer()
        bad={'plan':{'filters':[],'by':[],'select':[{'column':'c999'}]}}
        view={'columns':['c0'],'strategy':'head'}
        r=collect(s,ReplayModel([view,bad,bad]),tok,p)
        self.assertEqual(r['prediction']['status'],'failed')
        self.assertEqual(r['prediction']['metrics']['repairs'],1)
        self.assertEqual(r['prediction']['metrics']['model_calls'],3)
        replay(s,r,tok,p)
        with self.assertRaises(ValueError):replay({**s,'split':'validation'},r,tok,p)
        with self.assertRaises(ValueError):collect({**s,'split':'test'},ReplayModel([]),tok,p)

    def sample(self,value=1):
        return {'dataset':'databench','split':'train','id':'synthetic','table_id':'t',
            'question':'How many rows?','reference':'PRIVATE',
            'table':{'headers':['x'],'types':['number'],'rows':[[value],[2]]}}

    def test_success_replay_private_isolation_and_tampering(self):
        s=self.sample();p=Protocol('L2');tok=Tokenizer()
        r=collect(s,ReplayModel([{'plan':{'filters':[],'by':[],'select':[{'fn':'count'}]}},
            {'result_id':'result','format':'scalar','index':0}]),tok,p)
        self.assertEqual(r['prediction']['answer'],2)
        self.assertEqual(replay(s,r,tok,p)['events_replayed'],2)
        hidden={**s,'reference':'CHANGED'};replay(hidden,r,tok,p)
        changed=deepcopy(r);changed['backend_events'][0]['messages'][1]['content']='tampered'
        with self.assertRaises(ValueError):replay(s,changed,tok,p)
        with self.assertRaises(ValueError):replay(s,r,tok,Protocol('L3'))

    def test_unhandled_executor_failure_stays_in_record(self):
        s=self.sample(2**80);p=Protocol('L2');tok=Tokenizer()
        r=collect(s,ReplayModel([{'plan':{'filters':[],'by':[],'select':[{'fn':'count'}]}}]),tok,p)
        self.assertEqual(r['unhandled_exception']['type'],'OverflowError')
        self.assertIsNone(r['prediction']);self.assertFalse(r['training_approved'])
        replay(s,r,tok,p)
