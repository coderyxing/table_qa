"""验证公共关键行对照的隔离、失败分母、成本与审计，不测试模型提分。"""
import json
import unittest

from tableqa.core import ExecutionError
from tableqa.experiments import settings
from tableqa.models import ContextLimitError, ReplayModel
from tableqa.operation_language import FOUR_TYPES
from tableqa.quality import audit_trajectory
from tableqa.representation import (ARMS, answer_arm, audit_description,
    evidence_messages, generate_descriptions, restored_rows, template_rows, validate_judgment)
from tableqa.row_abstracts import predict_row_qa
from tableqa.data import example
from scripts.analyze_representation_study import token_cost


class RepresentationTests(unittest.TestCase):
    def setUp(self):
        self.sample = example('wikitq','validation','dev','t',['City','Count'],
                              [['A',2],['B',3]],'Which cities?',['REFERENCE_SECRET'])
        self.cfg = settings('A4',operation_protocol=FOUR_TYPES,compact=True)

    def prepare(self):
        return predict_row_qa(self.sample, ReplayModel([{'operations':[
            {'op':'Generate_key_rows_abstract'}]}]), self.cfg, preparation_only=True)

    def test_preparation_stops_without_a_fake_answer(self):
        p = self.prepare()
        self.assertEqual(p['status'],'prepared')
        self.assertIsNone(p['answer'])
        self.assertEqual(p['metrics']['phase_calls'],{'plan':1})
        self.assertEqual(audit_trajectory(self.sample,p)['decision'],'rejected')
        self.assertEqual(len(restored_rows(self.sample,p)),2)

    def test_three_arms_share_rows_and_system_without_reference(self):
        rows = restored_rows(self.sample,self.prepare())
        texts = template_rows(rows)
        messages = [evidence_messages(self.sample,rows,a,texts) for a in ARMS]
        self.assertEqual(len({m[0]['content'] for m in messages}),1)
        for m in messages:
            payload=json.loads(m[1]['content'])
            self.assertEqual([r['row_id'] for r in payload['evidence']['rows']],['r0','r1'])
            self.assertNotIn('REFERENCE_SECRET',str(m))
        with self.assertRaises(ExecutionError):
            evidence_messages(self.sample,rows,'model',texts[:1])

    def test_summary_failure_does_not_delete_table_and_template_cases(self):
        p=self.prepare()
        summary=generate_descriptions(self.sample,p,ReplayModel([{'rows':[]},{'rows':[]}]),self.cfg)
        self.assertEqual(summary['status'],'failed')
        for arm in ARMS:
            result=answer_arm(self.sample,p,summary,arm,ReplayModel([{'answer':['A','B']}]),self.cfg)
            self.assertEqual(result['status'],'failed' if arm=='model' else 'ok')
            self.assertEqual(result['metrics']['qa']['model_calls'],0 if arm=='model' else 1)

    def test_common_preparation_failure_has_all_three_predictions(self):
        p=predict_row_qa(self.sample,ReplayModel(['{}','{}']),self.cfg,preparation_only=True)
        summary=generate_descriptions(self.sample,p,ReplayModel([]),self.cfg)
        results=[answer_arm(self.sample,p,summary,a,ReplayModel([]),self.cfg) for a in ARMS]
        self.assertTrue(all(r['status']=='failed' for r in results))
        self.assertTrue(all(r['metrics']['qa']['model_calls']==0 for r in results))

    def test_upstream_context_failure_is_preserved_without_double_counting(self):
        class OverBudget:
            def generate(self, messages):
                raise ContextLimitError(4000, 3584)
        p=predict_row_qa(self.sample,OverBudget(),self.cfg,preparation_only=True)
        result=answer_arm(self.sample,p,{},'table',ReplayModel([]),self.cfg)
        self.assertEqual(result['failure_stage'],'preparation')
        self.assertEqual(result['upstream_failure'],p['failure'])
        self.assertEqual(result['upstream_failure']['type'],'ContextLimitError')
        self.assertEqual(result['upstream_failure']['input_tokens'],4000)
        self.assertEqual(result['metrics']['input_context_overflow'],1)
        self.assertEqual(result['metrics']['qa']['model_calls'],0)
        result['upstream_failure']['input_tokens']=0
        self.assertEqual(p['failure']['input_tokens'],4000)

    def test_summary_and_qa_failures_keep_their_actual_stage(self):
        p=self.prepare()
        summary=generate_descriptions(self.sample,p,ReplayModel([{'rows':[]},{'rows':[]}]),self.cfg)
        result=answer_arm(self.sample,p,summary,'model',ReplayModel([]),self.cfg)
        self.assertEqual(result['failure_stage'],'summary')
        self.assertEqual(result['upstream_failure'],summary['failure'])
        bad=answer_arm(self.sample,p,{},'table',ReplayModel([[],[]]),self.cfg)
        self.assertEqual(bad['failure_stage'],'qa')
        self.assertIsNone(bad['upstream_failure'])
        good=answer_arm(self.sample,p,{},'table',ReplayModel([{'answer':['A']}]),self.cfg)
        self.assertIsNone(good['failure_stage'])
        self.assertIsNone(good['upstream_failure'])

    def test_model_cost_includes_all_summary_calls_and_remaining_repair_budget(self):
        p=self.prepare()
        summary=generate_descriptions(self.sample,p,ReplayModel([
            {'rows':[{'row_id':'r0','text':'City=A; Count=2'}]},
            {'rows':[{'row_id':'r1','text':'City=B; Count=3'}]}]),self.cfg)
        result=answer_arm(self.sample,p,summary,'model',ReplayModel([['A','B'],{'answer':['A','B']}]),self.cfg)
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['metrics']['model_calls'],5)
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertFalse(result['training_approved'])

    def test_ai_judgment_is_blind_and_never_claims_human_approval(self):
        row=restored_rows(self.sample,self.prepare())[0]
        result=audit_description(self.sample,row,'City=A; Count=2',ReplayModel([
            {'supported':True,'issues':[]}]))
        self.assertEqual(result['reviewer_type'],'AI')
        self.assertFalse(result['human_review'])
        self.assertNotIn('REFERENCE_SECRET',str(result['generation_trace']))
        payload=json.loads(result['generation_trace'][0]['messages'][1]['content'])
        self.assertEqual(set(payload),{'row_id','fields','description'})
        self.assertNotIn(self.sample['question'],str(result['generation_trace']))
        self.assertEqual(result['review_protocol'],'row-fidelity-v2-no-question')
        for value in [{'supported':True,'issues':['wrong']},{'supported':False,'issues':[]}]:
            with self.assertRaises(ExecutionError):validate_judgment(value)
        with self.assertRaises(ExecutionError):
            validate_judgment({'supported':False,'issues':['specific unsupported or omitted claim']})

    def test_cost_reconciliation_distinguishes_refusal_from_unknown_backend_work(self):
        events=[{'response':{'input_tokens':100,'output_tokens':8},'error':None},
                {'response':None,'error':'ContextLimitError: 4000 > 3584'},
                {'response':None,'error':'RuntimeError: connection lost after dispatch'}]
        result=token_cost(events)
        self.assertEqual(result['attempted_calls'],3)
        self.assertEqual(result['returned_calls'],1)
        self.assertEqual(result['input_budget_refusals_before_gpu'],1)
        self.assertEqual(result['returned_input_tokens'],100)
        self.assertEqual(result['returned_output_tokens'],8)
        self.assertEqual(result['unknown_backend_calls'],1)
        self.assertFalse(result['model_token_cost_complete'])
        self.assertTrue(token_cost(events[:2])['model_token_cost_complete'])


if __name__=='__main__':
    unittest.main()
