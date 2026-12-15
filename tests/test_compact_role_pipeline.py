"""紧凑声明必须走真实三阶段入口及重放，不能只证明 JSON 往返。"""
from copy import deepcopy
import json
import unittest

from tableqa import compact_role_declarations as compact
from tableqa.models import ReplayModel
from tableqa.role_pipeline import predict, replay
from tests import test_role_pipeline


class CompactRolePipelineTests(unittest.TestCase):
    def fixture(self):
        return test_role_pipeline.RolePipelineTests().fixture()

    def test_ranges_preserve_actual_execution_evidence_and_qa_messages(self):
        sample,declaration,plan,cfg=self.fixture()
        wire=deepcopy(declaration)
        wire['domains'][0]['input_rows']={'ranges':[[0,1]]}
        wire['domains'][0]['output_rows']={'ranges':[[0,0]]}
        original=predict(sample,ReplayModel([declaration,plan]),ReplayModel([{'answer':0}]),cfg)
        candidate=predict(sample,ReplayModel([wire,plan]),ReplayModel([{'answer':0}]),cfg,
                          declaration_protocol='compact_ranges')
        self.assertEqual(candidate['status'],'ok')
        self.assertNotEqual(candidate['method'],original['method'])
        self.assertEqual(candidate['declaration']['domains'],original['declaration']['domains'])
        for field in ('answer','operations','execution_trace','prepared_signature','qa_verification'):
            self.assertEqual(candidate[field],original[field],field)
        for index in (1,2):
            self.assertEqual(candidate['generation_trace'][index]['messages'],
                             original['generation_trace'][index]['messages'])
        self.assertEqual(replay(sample,candidate,cfg,declaration_protocol='compact_ranges')['events_replayed'],3)
        with self.assertRaises(ValueError):replay(sample,candidate,cfg)
        changed=deepcopy(candidate);changed['method']=original['method']
        with self.assertRaises(ValueError):replay(sample,changed,cfg,declaration_protocol='compact_ranges')
        sample['reference']='another secret';sample['highlighted_cells']=[]
        self.assertEqual(replay(sample,candidate,cfg,declaration_protocol='compact_ranges')['events_replayed'],3)

    def test_invalid_range_repair_uses_original_shared_budget(self):
        sample,declaration,plan,cfg=self.fixture()
        bad=deepcopy(declaration);bad['domains'][0]['input_rows']={'ranges':[[0,2]]}
        result=predict(sample,ReplayModel([bad,declaration,plan]),ReplayModel([{'answer':1}]),cfg,
                       declaration_protocol='compact_ranges')
        self.assertEqual(result['failure_stage'],'qa')
        self.assertEqual(result['metrics']['model_calls'],4)
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertIsNone(result['answer'])
        self.assertEqual(replay(sample,result,cfg,declaration_protocol='compact_ranges')['events_replayed'],4)

    def test_binding_codec_source_and_envelope_are_strict(self):
        sample,declaration,_,_=self.fixture();binding=compact.request(sample)['binding']
        parsed=compact.parse(sample,json.dumps(declaration),binding)
        self.assertIsNotNone(compact.to_contract(sample,parsed))
        for key in ('method','codec_version','public_input_hash'):
            changed=deepcopy(binding);changed[key]='tampered'
            with self.subTest(key=key),self.assertRaises(ValueError):
                compact.parse(sample,json.dumps(declaration),changed)
            altered=deepcopy(parsed);altered['binding']=changed
            with self.assertRaises(ValueError):compact.to_contract(sample,altered)
        for text in ('{"domains":[],"domains":[]}',json.dumps(declaration)[:-1]):
            with self.assertRaises(ValueError):compact.parse(sample,text,binding)
        with self.assertRaises(ValueError):
            predict(sample,ReplayModel([]),ReplayModel([]),self.fixture()[3],declaration_protocol='guess')
