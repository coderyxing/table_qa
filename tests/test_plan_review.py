"""复查隔离、预算及失败不回退的真实执行回归。"""
import unittest
from copy import deepcopy
from scripts.run_accuracy_study import cfg
from tableqa.accuracy_repair import prepare, answer
from tableqa.data import example
from tableqa.models import ReplayModel
from tableqa.plan_review import review_preparation, initial_review_messages


class PlanReviewTests(unittest.TestCase):
    def setUp(self):
        self.sample = example('fetaqa','validation','q','t',['Year','Name'],
            [['2001','A'],['2002','B']], 'Who appeared in 2001 and 2002?', 'SECRET')
        self.ops = [{'op':'Generate_key_rows_abstract'}]
        self.original = prepare(self.sample, ReplayModel([{'operations':self.ops}]),cfg(),'R2')

    def test_real_revision_and_reference_isolation(self):
        revised = review_preparation(self.sample,self.original,
            ReplayModel([{'operations':self.ops}]),cfg())
        self.assertEqual(revised['status'],'prepared')
        self.assertEqual(revised['metrics']['repairs'],1)
        self.assertEqual(revised['metrics']['model_calls'],2)
        self.assertNotIn('SECRET',str(revised['generation_trace']))
        self.assertEqual(initial_review_messages(self.sample,self.original,cfg()),
                         revised['generation_trace'][0]['messages'])
        self.assertEqual(revised['metrics']['phase_calls'],{'plan':1,'plan_review':1})
        changed = deepcopy(self.sample); changed['reference']='OTHER'
        other = review_preparation(changed,self.original,ReplayModel([{'operations':self.ops}]),cfg())
        self.assertEqual(revised['generation_trace'][0]['messages'],other['generation_trace'][0]['messages'])

    def test_no_fallback_and_no_extra_qa_repair(self):
        bad = review_preparation(self.sample,self.original,ReplayModel([{'operations':[
            {'op':'Select_key_rows','mode':'filter','column':'missing','cmp':'eq','value':'A'},
            *self.ops]}]),cfg())
        self.assertEqual(bad['status'],'failed')
        self.assertEqual(bad['metrics']['repairs'],1)
        good = review_preparation(self.sample,self.original,ReplayModel([{'operations':self.ops}]),cfg())
        pred = answer(self.sample,good,ReplayModel([{'answer':[]},{'answer':'should not be called'}]),cfg(),'R2')
        self.assertEqual(pred['status'],'failed')
        self.assertEqual(len(pred['generation_trace']),1)

    def test_used_budget_skips_without_model_call(self):
        old = deepcopy(self.original); old['metrics']['repairs']=1
        out = review_preparation(self.sample,old,ReplayModel([]),cfg())
        self.assertEqual(out['review_status'],'ineligible')
        self.assertEqual(out['operations'],old['operations'])
