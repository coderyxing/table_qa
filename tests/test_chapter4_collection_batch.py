import json
from pathlib import Path
import tempfile
import unittest
from tableqa.chapter4_collection import collect_batch
from tableqa.data import digest,table_fingerprint


class Codec:
    def encode(self,text,**kwargs):return [ord(c) for c in text]
    def decode(self,ids,**kwargs):return ''.join(chr(i) for i in ids)
    def apply_chat_template(self,messages,**kwargs):return [1,2,3]


class BatchTests(unittest.TestCase):
    def fixtures(self):
        table={'headers':['x'],'types':['number'],'rows':[[1],[2]]}
        samples=[{'dataset':'databench','split':'train','id':str(i),'table_id':'synthetic',
            'table':table,'question':'Synthetic count only','table_fingerprint':table_fingerprint(table)} for i in range(100)]
        variants=[('L2','none',3),('L3','none',3),('L4','none',5),('L4','no_probe',5),('L4','generic_feedback',5)]
        episodes=[{'source_index':i,'id':s['id'],'table_id':s['table_id'],'group':g,'ablation':a,
            'max_calls':cap,'repair_cap':int(g=='L4')} for i,s in enumerate(samples) for g,a,cap in variants]
        return samples,{'samples_hash':digest(samples),'episodes':episodes,'max_generation_attempts':2100}

    def test_full500_cpu_batch_is_preserved_and_cannot_restart(self):
        samples,registration=self.fixtures();tok=Codec()
        class Model:
            def generate(self,messages):
                phase=json.loads(messages[1]['content'])['phase']
                value=({'columns':['c0'],'strategy':'head'} if phase=='view' else
                    {'plan':{'filters':[],'by':[],'select':[{'fn':'count'}]}} if phase=='plan' else
                    {'result_id':'result','format':'scalar','index':0})
                text=json.dumps(value);ids=tok.encode(text)
                return {'text':text,'raw_text':text,'input_token_ids':[1,2,3],'output_token_ids':ids,
                    'input_tokens':3,'output_tokens':len(ids),'cache_hit':False,'backend':'cpu-fixture'}
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/'batch'
            report=collect_batch(samples,registration,lambda s:s,Model(),tok,tok,output)
            self.assertEqual(report['completed'],500);self.assertEqual(report['attempts'],1400)
            self.assertFalse(report['training_approved']);self.assertEqual(len(list(output.glob('[0-9]*.json'))),500)
            with self.assertRaises(FileExistsError):collect_batch(samples,registration,lambda s:s,Model(),tok,tok,output)

    def test_missing_task_rejected_before_creating_directory(self):
        samples,registration=self.fixtures();registration['episodes'].pop()
        with tempfile.TemporaryDirectory() as temp:
            output=Path(temp)/'bad'
            with self.assertRaises(ValueError):collect_batch(samples,registration,lambda s:s,None,Codec(),Codec(),output)
            self.assertFalse(output.exists())
