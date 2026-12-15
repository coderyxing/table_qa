"""完整合成例过真实解析/范围编译；缺字段仍拒绝，不篡改旧契约。"""
from copy import deepcopy
import json
import unittest
from tableqa import role_scope_schema_v2 as schema,role_scope_declarations as original
from tableqa.contracts import ContractError
from tests.test_role_pipeline import RolePipelineTests


class ScopeSchemaV2Tests(unittest.TestCase):
    def test_full_pipeline_replay_and_shared_repair(self):
        from tableqa.role_pipeline import predict,replay
        from tableqa.models import ReplayModel
        sample,_,plan,cfg=RolePipelineTests().fixture()
        bad=deepcopy(schema.EXAMPLE);del bad['conditions'][0]['after']
        result=predict(sample,ReplayModel([bad,schema.EXAMPLE,plan]),ReplayModel([{'answer':0}]),cfg,
                       declaration_protocol='explicit_scope_schema_v2')
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['metrics']['model_calls'],4)
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertEqual(replay(sample,result,cfg,declaration_protocol='explicit_scope_schema_v2')['events_replayed'],4)
        with self.assertRaises(ValueError):replay(sample,result,cfg,declaration_protocol='derived_scopes')
        changed=deepcopy(result['declaration']);changed['schema_prompt']['messages_hash']='tampered'
        with self.assertRaises(ContractError):schema.to_contract(sample,changed)

    def test_example_compiles_and_uses_real_contract(self):
        sample,_,_,_=RolePipelineTests().fixture()
        result=schema.parse(sample,json.dumps(schema.EXAMPLE),schema.request(sample)['binding'])
        self.assertTrue(result['hard_check_eligible'])
        self.assertEqual(result['scope_inputs'],{'person':'source','round':'person'})
        schema.to_contract(sample,result)
        self.assertFalse(result['scope_compilation']['assertion_truth_evaluated'])

    def test_missing_after_still_rejected(self):
        sample,_,_,_=RolePipelineTests().fixture();wire=deepcopy(schema.EXAMPLE)
        del wire['conditions'][0]['after']
        with self.assertRaises(ContractError):schema.parse(sample,json.dumps(wire),schema.request(sample)['binding'])

    def test_protocol_binding_and_reference_isolation(self):
        sample,_,_,_=RolePipelineTests().fixture();request=schema.request(sample)
        self.assertNotIn('SECRET_REFERENCE',json.dumps(request['messages']))
        self.assertNotEqual(request['binding'],original.request(sample)['binding'])
        with self.assertRaises(ContractError):schema.parse(sample,json.dumps(schema.EXAMPLE),original.request(sample)['binding'])
