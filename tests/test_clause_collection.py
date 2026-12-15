"""待审采集的真实预算/隔离/失败重放，不把fixture称模型准确率。"""
from copy import deepcopy
import json
import unittest

from tableqa.clause_collection import request,parse,collect,replay,complete,planning_messages
from tableqa.models import ReplayModel,ContextLimitError
from tests.test_domain_supervision import fixture


class ClauseCollectionTests(unittest.TestCase):
    def setUp(self):
        self.sample,self.ops,_,_,self.cfg=fixture()
        self.clauses={'conditions':['2001 and 2002'],'unresolved':False,'issues':[]}
        from tableqa.operation_language import encode_operations,FOUR_TYPES
        self.plan={'operations':encode_operations(self.ops,FOUR_TYPES)}

    def test_source_private_values_and_reference_not_in_clause_messages(self):
        s=deepcopy(self.sample);s['table']['rows'][0][1]='PRIVATE_CELL_SENTINEL';s['reference']='PRIVATE_LABEL_SENTINEL'
        actual=request(s)
        self.assertNotIn('PRIVATE_',json.dumps(actual['messages']))
        self.assertEqual(actual['messages'],request(self.sample)['messages'])
        self.assertNotEqual(actual['binding'],request(self.sample)['binding'])
        with self.assertRaisesRegex(ValueError,'source'):parse(s,json.dumps(self.clauses),request(self.sample)['binding'])

    def test_strict_fragment_schema_and_unknown_not_a_fake_approval(self):
        for quotes in [['2001','2001'],['not in question'],[' 2001'],[{'quote':'2001'}]]:
            with self.assertRaises(ValueError):parse(self.sample,json.dumps(dict(self.clauses,conditions=quotes)),request(self.sample)['binding'])
        result=parse(self.sample,json.dumps(self.clauses),request(self.sample)['binding'])
        self.assertEqual(result['conditions'],[{'id':'c0','quote':'2001 and 2002'}])
        self.assertEqual(result['semantic_completeness'],'not_proven')

    def test_complete_candidate_has_three_calls_and_no_semantic_approval(self):
        result=collect(self.sample,ReplayModel([self.clauses,self.plan]),ReplayModel([{'answer':1}]),self.cfg)
        self.assertEqual(result['status'],'candidate_complete')
        self.assertEqual(result['metrics']['model_calls'],3)
        self.assertEqual(result['metrics']['repairs'],0)
        self.assertIsNone(result['metrics']['input_tokens'])
        self.assertFalse(result['training_approved'])
        self.assertEqual(result['preparation']['generation_trace'][0]['messages'],planning_messages(self.sample,result['declaration'],self.cfg))
        self.assertTrue(replay(self.sample,result,self.cfg)['passed'])

    def test_one_repair_is_shared_across_all_stages(self):
        result=collect(self.sample,ReplayModel([{'conditions':[]},self.clauses,{'operations':[]}]),ReplayModel([]),self.cfg)
        self.assertEqual(result['failure_stage'],'plan')
        self.assertEqual(result['metrics']['model_calls'],3)
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertTrue(replay(self.sample,result,self.cfg)['passed'])
        result=collect(self.sample,ReplayModel([self.clauses,{'operations':[]},self.plan]),
                       ReplayModel([{'answer':True},{'answer':1}]),self.cfg)
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['failure_stage'],'qa')
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertEqual(result['metrics']['model_calls'],4)
        self.assertTrue(replay(self.sample,result,self.cfg)['passed'])

    def test_unresolved_stops_without_retry_or_plan(self):
        unresolved={'conditions':[],'unresolved':True,'issues':['Ambiguous literal scope.']}
        result=collect(self.sample,ReplayModel([unresolved]),ReplayModel([]),self.cfg)
        self.assertEqual(result['metrics']['model_calls'],1)
        self.assertEqual(result['metrics']['repairs'],0)
        self.assertEqual(result['failure_stage'],'conditions')
        self.assertTrue(replay(self.sample,result,self.cfg)['passed'])

    def test_backend_exceptions_and_context_limits_replay_without_generation(self):
        class Backend:
            def __init__(self,error):self.error=error
            def generate(self,messages):raise self.error
        for error in [ContextLimitError(4000,3584),FileNotFoundError('synthetic missing file')]:
            result=collect(self.sample,Backend(error),ReplayModel([]),self.cfg)
            self.assertEqual(result['status'],'failed')
            self.assertEqual(result['metrics']['model_calls'],1)
            self.assertTrue(replay(self.sample,result,self.cfg)['passed'])

    def test_reference_mutation_and_trace_tamper(self):
        result=collect(self.sample,ReplayModel([self.clauses,self.plan]),ReplayModel([{'answer':1}]),self.cfg)
        changed=deepcopy(self.sample);changed['reference']=0
        self.assertTrue(replay(changed,result,self.cfg)['passed'])
        result['generation_trace'][0]['messages'][1]['content']='tampered'
        with self.assertRaisesRegex(ValueError,'message'):replay(self.sample,result,self.cfg)

    def test_wikitq_and_nontrain_guard(self):
        s=deepcopy(self.sample);s.update(dataset='wikitq',task='short',reference=['B'])
        result=collect(s,ReplayModel([self.clauses,self.plan]),ReplayModel([{'answer':['B']}]),self.cfg)
        self.assertEqual(result['status'],'candidate_complete')
        self.assertTrue(replay(s,result,self.cfg)['passed'])
        s['split']='validation'
        with self.assertRaisesRegex(ValueError,'train'):request(s)

    def test_single_card_stages_resume_without_teacher_generation_or_repair_reset(self):
        teacher=collect(self.sample,ReplayModel([self.clauses,{'operations':[]},self.plan]),
                        ReplayModel([]),self.cfg,preparation_only=True)
        self.assertEqual(teacher['status'],'candidate_prepared')
        self.assertEqual(teacher['metrics']['model_calls'],3)
        result=complete(self.sample,teacher,ReplayModel([{'answer':True},{'answer':1}]),self.cfg)
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['failure_stage'],'qa')
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertEqual(result['metrics']['model_calls'],4)
        self.assertTrue(replay(self.sample,result,self.cfg)['passed'])
        self.assertTrue(replay(self.sample,teacher,self.cfg)['passed'])


if __name__=='__main__':unittest.main()
