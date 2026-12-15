"""独立few-shot/复核候选的真实CPU闭环；不等同于真实模型增益。"""
from copy import deepcopy
import json
import unittest

from scripts.run_accuracy_study import cfg
from tableqa.accuracy_repair import prepare as original_prepare, answer as original_answer
from tableqa.data import example
from tableqa.models import ReplayModel
from tableqa.tabfact_reflexion import prepare,answer,configuration,synthetic_examples


class TabfactReflexionTests(unittest.TestCase):
    def setUp(self):
        self.sample=example('tabfact','train','synthetic-question','synthetic-table',
            ['Region','Measure'],[['Birch',9],['Iris',14]],
            'No region named Quartz has a Measure above 20.',1)
        self.empty_ops=[{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq',
                         'value':'Quartz','type':'text'}, {'op':'Generate_key_rows_abstract'}]
        self.simple_ops=[{'op':'Generate_key_rows_abstract'}]

    def test_examples_really_execute_and_have_balanced_qa_targets(self):
        rows=synthetic_examples()
        self.assertEqual([r['qa_output']['answer'] for r in rows],[1,0])
        self.assertEqual(rows[0]['executed_trace'][-1]['after']['row_ids'],['r0','r1'])
        self.assertEqual(rows[1]['executed_trace'][-1]['after']['row_ids'],['r1'])
        self.assertTrue(all(r['synthetic_only'] for r in rows))

    def test_baseline_actual_messages_remain_original_r2(self):
        settings=configuration(cfg(),'baseline')
        p=prepare(self.sample,ReplayModel([{'operations':self.simple_ops}]),settings,'baseline')
        original=original_prepare(self.sample,ReplayModel([{'operations':self.simple_ops}]),settings,'R2')
        self.assertEqual(p['generation_trace'][0]['messages'],original['generation_trace'][0]['messages'])
        q=answer(self.sample,p,ReplayModel([{'answer':1}]),settings,'baseline')
        old_q=original_answer(self.sample,original,ReplayModel([{'answer':1}]),settings,'R2')
        self.assertEqual(q['initial_messages'],old_q['initial_messages'])

    def test_two_execution_retries_and_qa_share_total_four_attempts(self):
        settings=configuration(cfg(),'reflection')
        p=prepare(self.sample,ReplayModel(['{}','{}',{'operations':self.empty_ops}]),settings,'reflection')
        self.assertEqual(p['status'],'prepared')
        self.assertEqual(p['metrics']['repairs'],2)
        self.assertEqual(p['strategy_reflection']['decision'],'skip_shared_budget_exhausted')
        q=answer(self.sample,p,ReplayModel([{'answer':1}]),settings,'reflection')
        self.assertEqual(q['metrics']['model_calls'],4)

    def test_valid_empty_plan_is_reviewed_but_not_forced_to_change(self):
        settings=configuration(cfg(),'reflection')
        p=prepare(self.sample,ReplayModel([{'operations':self.empty_ops},{'operations':self.empty_ops}]),settings,'reflection')
        self.assertEqual(p['strategy_reflection']['decision'],'unchanged')
        self.assertEqual(p['metrics']['repairs'],1)
        self.assertEqual(p['trace'][-1]['after']['rows'],[])
        review=json.loads(p['generation_trace'][1]['messages'][1]['content'])
        self.assertFalse(review['risk_feedback']['violations_proven'])
        q=answer(self.sample,p,ReplayModel([{'answer':1}]),settings,'reflection')
        self.assertEqual(q['status'],'ok')

    def test_bad_reflection_keeps_committed_plan_and_one_remaining_qa_repair(self):
        settings=configuration(cfg(),'both')
        p=prepare(self.sample,ReplayModel([{'operations':self.empty_ops},'{}']),settings,'both')
        self.assertEqual(p['strategy_reflection']['decision'],'failed_retain_committed_plan')
        self.assertEqual(p['operation_chain'],self.empty_ops)
        q=answer(self.sample,p,ReplayModel([{'answer':True},{'answer':1}]),settings,'both')
        self.assertEqual(q['metrics']['model_calls'],4)
        self.assertEqual(q['metrics']['repairs'],2)
        self.assertFalse(q['teacher_chain_approved'])

    def test_fewshot_in_both_stages_and_reference_or_source_isolation(self):
        settings=configuration(cfg(),'fewshot');sample=deepcopy(self.sample);sample['reference']='REFERENCE_SECRET'
        p=prepare(sample,ReplayModel([{'operations':self.simple_ops}]),settings,'fewshot')
        q=answer(sample,p,ReplayModel([{'answer':1}]),settings,'fewshot')
        self.assertIn('Synthetic solved examples',p['generation_trace'][0]['messages'][0]['content'])
        self.assertIn('one supported, one refuted',q['initial_messages'][0]['content'])
        self.assertNotIn('REFERENCE_SECRET',str(p['generation_trace'])+str(q['initial_messages']))
        changed=deepcopy(sample);changed['question']='Another statement'
        with self.assertRaises(ValueError):answer(changed,p,None,settings,'fewshot')
        with self.assertRaises(ValueError):answer(sample,p,None,configuration(cfg(),'both'),'both')

    def test_no_warning_has_no_extra_review_and_failed_plan_keeps_denominator(self):
        settings=configuration(cfg(),'reflection')
        p=prepare(self.sample,ReplayModel([{'operations':self.simple_ops}]),settings,'reflection')
        self.assertEqual(p['strategy_reflection']['decision'],'skip_no_risk_flag')
        self.assertEqual(p['metrics']['model_calls'],1)
        p=prepare(self.sample,ReplayModel(['{}','{}','{}']),settings,'reflection')
        self.assertEqual(p['status'],'failed')
        q=answer(self.sample,p,None,settings,'reflection')
        self.assertEqual(q['status'],'failed')
        self.assertEqual(len(q['generation_trace']),0)

    def test_real_bulk_dispatch_keeps_variant_specific_budget(self):
        from scripts.run_r2_training_pilot import pipeline
        for variant,cap in [('baseline',3),('fewshot',3),('budget2',4),('reflection',4),('both',4)]:
            prep,qa,settings=pipeline({'method':'tabfact-reflexion-fewshot-train-pilot-v1','variant':variant})
            self.assertEqual(settings.max_repairs+2,cap)
            p=prep(self.sample,ReplayModel([{'operations':self.simple_ops}]),settings)
            q=qa(self.sample,p,ReplayModel([{'answer':1}]),settings)
            self.assertEqual(q['status'],'ok')


if __name__=='__main__':
    unittest.main()
