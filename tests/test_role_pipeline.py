"""角色模型入口和完整准备/QA重放，使用独立合成响应而非真实训练结果。"""
from copy import deepcopy
import json
import unittest

from tableqa.inference import Settings
from tableqa.models import ReplayModel, ContextLimitError
from tableqa.operation_language import FOUR_TYPES
from tableqa.role_declarations import request, parse, strict_object
from tableqa.role_pipeline import predict, replay


class RolePipelineTests(unittest.TestCase):
    def fixture(self):
        sample={'dataset':'synthetic','id':'case1','task':'verification','question':'Dara was selected before round 6.',
            'table':{'headers':['Name','Round'],'rows':[['Dara',8],['Mira',2]]},
            'reference':'SECRET_REFERENCE','highlighted_cells':[[1,1]],'split':'train'}
        selection={'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'Dara'}
        declaration={'conditions':[{'id':'person','quote':'Dara','role':'selection','operation':selection,'after':[]},
            {'id':'round','quote':'before round 6','role':'assertion',
             'assertion':{'kind':'cell','column':'c1','cmp':'lt','value':6,'type':'number'},'after':['person']}],
            'domains':[{'condition_id':'person','status':'resolved','input_rows':['r0','r1'],'output_rows':['r0']},
                       {'condition_id':'round','status':'resolved','input_rows':['r0'],'output_rows':['r0']}],
            'unresolved':False,'issues':[]}
        plan={'operations':[selection,{'op':'Generate_key_rows_abstract'}]}
        return sample,declaration,plan,Settings(mode='A4',operation_protocol=FOUR_TYPES)

    def test_real_entries_execute_and_replay_without_private_inputs(self):
        sample,declaration,plan,cfg=self.fixture()
        result=predict(sample,ReplayModel([declaration,plan]),ReplayModel([{'answer':0}]),cfg)
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['answer'],0)
        self.assertEqual(result['metrics']['model_calls'],3)
        self.assertEqual(result['metrics']['repairs'],0)
        self.assertEqual(replay(sample,result,cfg)['events_replayed'],3)
        messages=json.dumps([e['messages'] for e in result['generation_trace']])
        self.assertNotIn('SECRET_REFERENCE',messages)
        self.assertNotIn('highlighted_cells',messages)
        sample['reference']='CHANGED';sample['highlighted_cells']=[]
        self.assertEqual(replay(sample,result,cfg)['events_replayed'],3)
        altered=deepcopy(result);altered['generation_trace'][1]['messages'][1]['content']+=' changed'
        with self.assertRaises(ValueError):replay(sample,altered,cfg)

    def test_one_shared_repair_cannot_reset_at_qa_or_replace_bad_answer(self):
        sample,declaration,plan,cfg=self.fixture()
        bad=deepcopy(plan);bad['operations'][0]['cmp']='ne'
        result=predict(sample,ReplayModel([declaration,bad,plan]),ReplayModel([{'answer':1},{'answer':0}]),cfg)
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['failure_stage'],'qa')
        self.assertIsNone(result['answer'])
        self.assertEqual(result['qa_verification']['predicted_label'],1)
        self.assertEqual(result['metrics']['model_calls'],4)
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertEqual(replay(sample,result,cfg)['events_replayed'],4)

    def test_declaration_and_qa_schema_repair_are_both_bounded(self):
        sample,declaration,plan,cfg=self.fixture()
        fixed=predict(sample,ReplayModel(['bad JSON',declaration,plan]),ReplayModel([{'answer':0}]),cfg)
        self.assertEqual(fixed['status'],'ok')
        self.assertEqual(fixed['metrics']['phase_calls'],{'declaration':2,'plan':1,'qa':1})
        self.assertEqual(replay(sample,fixed,cfg)['events_replayed'],4)
        qa=predict(sample,ReplayModel([declaration,plan]),ReplayModel([{'answer':False},{'answer':0}]),cfg)
        self.assertEqual(qa['status'],'ok')
        self.assertEqual(qa['metrics']['repairs'],1)
        self.assertFalse(qa['generation_trace'][-2]['accepted'])
        self.assertEqual(replay(sample,qa,cfg)['events_replayed'],4)

    def test_context_failure_and_source_tampering_remain_visible(self):
        sample,declaration,plan,cfg=self.fixture()
        class TooLong:
            def generate(self,messages):raise ContextLimitError(5000,3584)
        result=predict(sample,TooLong(),ReplayModel([]),cfg)
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['metrics']['input_context_overflow'],1)
        self.assertIsNone(result['metrics']['input_tokens'])
        self.assertEqual(replay(sample,result,cfg)['events_replayed'],1)
        changed=deepcopy(sample);changed['id']='other'
        with self.assertRaises(ValueError):replay(changed,result,cfg)

    def test_role_schema_rejects_labels_unknown_rows_and_ambiguous_envelopes(self):
        sample,declaration,_,_=self.fixture();binding=request(sample)['binding']
        parsed=parse(sample,'```json\n'+json.dumps(declaration)+'\n```',binding)
        self.assertTrue(parsed['hard_check_eligible'])
        for variant in ('reference','row','literal'):
            changed=deepcopy(declaration)
            if variant=='reference':changed['reference']=0
            elif variant=='row':changed['domains'][0]['input_rows']=['r999']
            else:changed['conditions'][1]['assertion']={'kind':'literal','value':0}
            with self.subTest(variant=variant),self.assertRaises(ValueError):parse(sample,json.dumps(changed),binding)
        with self.assertRaises(ValueError):strict_object('{"x":1,"x":2}')
