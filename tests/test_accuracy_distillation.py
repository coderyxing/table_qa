"""训练门槛不能由答案命中、AI签名或开发题绕过。"""
import unittest
from copy import deepcopy

from tableqa.accuracy import prepare,answer
from tableqa.accuracy_training import review_identity,make_records,pilot_gate,preflight_record
from tableqa.data import example
from tableqa.experiments import settings
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES
from tableqa.training import prepare_training_data


class AccuracyTrainingTests(unittest.TestCase):
    def setUp(self):
        self.cfg=settings('A4',operation_protocol=FOUR_TYPES,compact=True,max_repairs=1)
        self.sample=example('wikitq','train','q','t',['City'],[['North']],'Which city?',['North'])
        self.prep=prepare(self.sample,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),self.cfg,'AB')
        self.pred=answer(self.sample,self.prep,ReplayModel([{'answer':['North']}]),self.cfg,'AB')
        self.review=dict(review_identity(self.sample,self.prep,self.pred),decision='accepted',conditions_checked=True)

    def test_no_weak_match_or_dev_source_can_bypass_review(self):
        with self.assertRaises(ValueError):make_records(self.sample,self.prep,self.pred,None,self.cfg,'AB','S1',1)
        s=deepcopy(self.sample);s['split']='validation'
        with self.assertRaises(ValueError):make_records(s,self.prep,self.pred,self.review,self.cfg,'AB','S1',1)

    def test_plan_and_qa_training_messages_match_inference_exactly(self):
        rows=make_records(self.sample,self.prep,self.pred,self.review,self.cfg,'AB','S1',1)
        self.assertEqual(rows[0]['messages'],self.prep['generation_trace'][0]['messages'])
        self.assertEqual(rows[1]['messages'],self.pred['initial_messages'])
        self.assertEqual(len({r['training_method_hash'] for r in rows}),1)
        compressed=make_records(self.sample,self.prep,self.pred,self.review,self.cfg,'AB','S2',1)
        self.assertNotEqual(rows[0]['training_method_hash'],compressed[0]['training_method_hash'])

    def test_fetaqa_ai_review_is_not_human_double_review(self):
        s=deepcopy(self.sample);s.update(dataset='fetaqa',task='freeform')
        p=prepare(s,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),self.cfg,'AB')
        pred=answer(s,p,ReplayModel([{'answer':'The city is North.'}]),self.cfg,'AB')
        review=dict(review_identity(s,p,pred),decision='accepted',conditions_checked=True,
                    reviewers=[{'id':'a','type':'AI','independent':True,'decision':'accepted'},
                               {'id':'b','type':'AI','independent':True,'decision':'accepted'}])
        with self.assertRaises(ValueError):make_records(s,p,pred,review,self.cfg,'AB','S1')

    def test_expansion_gate_counts_all_attempts(self):
        self.assertFalse(pilot_gate(100,69,True)['expansion_allowed'])
        self.assertFalse(pilot_gate(100,99,False)['expansion_allowed'])
        self.assertTrue(pilot_gate(100,70,True)['expansion_allowed'])
        with self.assertRaises(ValueError):pilot_gate(99,70,True)

    def test_training_guard_rejects_legacy_and_other_method_before_tokenization(self):
        rows=make_records(self.sample,self.prep,self.pred,self.review,self.cfg,'AB','S1',1)
        with self.assertRaises(ValueError):prepare_training_data({},rows+[{'id':'old'}],None)
        with self.assertRaises(ValueError):prepare_training_data({'training_method_hash':'wrong'},rows,None)
        rows[0]['stage']='row_abstracts'
        with self.assertRaises(ValueError):prepare_training_data({'training_method_hash':rows[0]['training_method_hash']},rows,None)

    def test_training_rejects_cross_candidate_prediction_even_with_fresh_review(self):
        pred=deepcopy(self.pred);pred['common_preparation_hash']='different'
        review=dict(review_identity(self.sample,self.prep,pred),decision='accepted',conditions_checked=True)
        with self.assertRaises(ValueError):make_records(self.sample,self.prep,pred,review,self.cfg,'AB','S1',1)

    def test_preflight_checks_each_online_budget_not_only_total_length(self):
        class Tokenizer:
            eos_token_id=1
            def apply_chat_template(self,messages,**kwargs):return 'x'*3600
            def encode(self,text,**kwargs):return [1]*len(text)
        row={'id':'q','dataset':'wikitq','messages':[],'target':'{}','kind':'answer'}
        with self.assertRaises(ValueError):preflight_record(row,Tokenizer())


if __name__=='__main__':unittest.main()
