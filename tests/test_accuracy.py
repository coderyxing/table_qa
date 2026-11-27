"""提分研究的隔离、真实执行、修复预算和确认集规则；不模拟真实提分。"""
from copy import deepcopy
import unittest

from tableqa.accuracy import (answer, prepare, direct_preparation, diagnose, select_confirmation,
                             task_messages, method_spec, repair_feedback)
from tableqa.data import example, table_fingerprint
from tableqa.experiments import settings
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES
from tableqa.representation import evidence_messages, restored_rows
from scripts.run_selected_representation import answer_selected


class AccuracyTests(unittest.TestCase):
    def setUp(self):
        self.sample=example('wikitq','validation','q','t',['City','Score'],[['North',7],['South',7]],
                            'Which cities have the highest score?', ['REFERENCE_SECRET'])
        self.cfg=settings('A4',operation_protocol=FOUR_TYPES,compact=True,max_repairs=1)
        self.ops={'operations':[{'op':'Generate_key_rows_abstract'}]}

    def test_baseline_is_identical_to_existing_selected_control(self):
        p=prepare(self.sample,ReplayModel([self.ops]),self.cfg,'baseline')
        old=answer_selected(self.sample,p,ReplayModel([{'answer':['North','South']}]),self.cfg,
              {'model_summary_enabled':False,'representations':{'wikitq':'template'}})
        new=answer(self.sample,p,ReplayModel([{'answer':['North','South']}]),self.cfg,'baseline')
        for k in ['answer','status','initial_messages','common_preparation_hash']:
            self.assertEqual(old[k],new[k])
        self.assertEqual(old['generation_trace'],new['generation_trace'])

    def test_A_changes_only_qa_prompt_and_not_evidence(self):
        p=prepare(self.sample,ReplayModel([self.ops]),self.cfg,'A')
        rows=restored_rows(self.sample,p)
        original=evidence_messages(self.sample,rows,'template')
        changed=task_messages(self.sample,rows,'template')
        self.assertEqual(original[1],changed[1])
        self.assertNotIn('REFERENCE_SECRET',str(changed))
        self.assertNotEqual(original[0],changed[0])

    def test_B_preserves_all_extreme_ties_in_real_execution(self):
        ops={'operations':[{'op':'Select_key_rows','mode':'extreme','column':'c1','which':'max'},
                           {'op':'Generate_key_rows_abstract'}]}
        p=prepare(self.sample,ReplayModel([ops]),self.cfg,'AB')
        self.assertEqual(p['status'],'prepared')
        self.assertEqual(len(restored_rows(self.sample,p)),2)
        self.assertIn('ALL tied',p['generation_trace'][0]['messages'][0]['content'])
        self.assertNotIn('REFERENCE_SECRET',str(p['generation_trace']))

    def test_C_repair_and_qa_share_one_budget(self):
        p=prepare(self.sample,ReplayModel(['{}',self.ops]),self.cfg,'ABC')
        self.assertEqual(p['metrics']['repairs'],1)
        self.assertIn('code',__import__('json').loads(p['generation_trace'][1]['messages'][1]['content'])['repair_feedback'])
        r=answer(self.sample,p,ReplayModel([{'answer':'bad'}, {'answer':['North']}]),self.cfg,'ABC')
        self.assertEqual(r['status'],'failed')
        self.assertEqual(r['metrics']['qa']['model_calls'],1)
        self.assertEqual(r['metrics']['repairs'],1)

    def test_freeform_list_is_rejected_not_coerced(self):
        s=deepcopy(self.sample);s.update(dataset='fetaqa',task='freeform')
        p=prepare(s,ReplayModel([self.ops]),self.cfg,'A')
        r=answer(s,p,ReplayModel([{'answer':['North']},{'answer':['North']}]),self.cfg,'A')
        self.assertEqual(r['status'],'failed')
        self.assertEqual(diagnose(s,p,r)['primary_error'],'answer_format_error')
        self.assertEqual(r['metrics']['model_calls'],3)

    def test_direct_control_has_no_teacher_calls_or_missing_rows(self):
        p=direct_preparation(self.sample)
        r=answer(self.sample,p,ReplayModel([{'answer':['North','South']}]),self.cfg,'direct')
        self.assertEqual(p['metrics']['model_calls'],0)
        self.assertEqual(len(restored_rows(self.sample,p)),2)
        self.assertEqual(r['metrics']['model_calls'],1)
        self.assertEqual(r['arm'],'table')

    def test_wrong_answer_does_not_imply_qa_error(self):
        p=prepare(self.sample,ReplayModel([self.ops]),self.cfg,'AB')
        r=answer(self.sample,p,ReplayModel([{'answer':['wrong']}]),self.cfg,'AB')
        self.assertEqual(diagnose(self.sample,p,r,0)['primary_error'],'pending_semantic_review')
        self.assertFalse(diagnose(self.sample,p,r,0)['human_reviewed'])

    def test_confirmation_excludes_train_and_prior_content_with_changed_ids(self):
        prior=[self.sample]
        clone=deepcopy(self.sample);clone.update(id='duplicate',table_id='renamed')
        train=deepcopy(self.sample);train.update(id='train',table_id='train-table')
        train['table']['rows']=[['Train',4]]
        good=deepcopy(self.sample);good.update(id='fresh',table_id='fresh-table')
        good['table']['rows']=[['Fresh',9]]
        index={'table_ids':['train-table'],'fingerprints':[table_fingerprint(train['table'])]}
        self.assertEqual(select_confirmation([clone,train,good],prior,index,n=1),[good])
        changed=deepcopy(good);changed['reference']=['different']
        self.assertEqual(select_confirmation([changed],prior,index,n=1)[0]['id'],'fresh')
        with self.assertRaises(ValueError):select_confirmation([clone,train],prior,index,n=1)

    def test_method_identity_and_error_feedback_are_bounded(self):
        hashes={__import__('tableqa.data',fromlist=['digest']).digest(method_spec(v,self.cfg))
                for v in ['baseline','A','AB','ABC']}
        self.assertEqual(len(hashes),4)
        self.assertLessEqual(len(repair_feedback(ValueError('x'*9000))['error']),384)


if __name__=='__main__':unittest.main()
