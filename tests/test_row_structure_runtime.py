"""opt-in编码只影响规划消息，执行和QA仍绑定原矩阵。"""
from copy import deepcopy
import json
import unittest
from tableqa.component_runtime import predict_component_candidate
from tableqa.models import ReplayModel
from tableqa.row_structure import decode_table,method_spec
from tests.test_component_messages import sample
from tests.test_component_chain import chain


class RowStructureRuntimeTests(unittest.TestCase):
    def test_explicit_variant_executes_original_source_and_preserves_qa_values(self):
        s=sample();s['table']['rows'].insert(0,['Section']*3);before=deepcopy(s)
        result=predict_component_candidate(s,ReplayModel([{'operations':chain()}]),
            ReplayModel([{'answer':'Synthetic replay only.'}]),plan_variant='row_structure')
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['method'],method_spec())
        payload=json.loads(result['generation_trace'][0]['messages'][1]['content'])
        self.assertEqual(decode_table(payload['sample']['table']),s['table'])
        self.assertEqual(result['execution_trace'][2]['component_audit']['input_row_ids'],['r1','r2'])
        self.assertEqual(result['execution_trace'][2]['after']['rows'],[{'wins':19,'losses':7}])
        self.assertEqual(s,before)

    def test_plan_repair_keeps_the_same_lossless_matrix_and_row_patterns(self):
        s=sample();s['table']['rows'].insert(0,['Section']*3)
        result=predict_component_candidate(s,ReplayModel([{'answer':'invalid stage'},{'operations':chain()}]),
            ReplayModel([{'answer':'Synthetic.'}]),plan_variant='row_structure')
        entries=[e for e in result['generation_trace'] if e['phase']=='plan']
        initial=json.loads(entries[0]['messages'][1]['content']);repaired=json.loads(entries[1]['messages'][1]['content'])
        repaired.pop('repair_feedback')
        self.assertEqual(initial,repaired)
        self.assertEqual(result['metrics']['repairs'],1)

    def test_default_variant_stays_explicitly_separate_and_unknown_name_fails(self):
        result=predict_component_candidate(sample(),ReplayModel([{'operations':chain()}]),
            ReplayModel([{'answer':'Synthetic.'}]))
        self.assertEqual(result['plan_variant'],'component')
        self.assertIsNone(result['plan_source_audit'])
        with self.assertRaises(ValueError):predict_component_candidate(sample(),ReplayModel([]),ReplayModel([]),plan_variant='typo')


if __name__=='__main__':unittest.main()
