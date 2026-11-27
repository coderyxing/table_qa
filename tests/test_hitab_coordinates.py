"""教师输入可逆压缩不丢结点值，不改变原文本路径筛选与QA表示。"""
import json
from copy import deepcopy
import unittest
from tests import test_hitab as fixtures
from scripts.run_accuracy_study import cfg
from tableqa.hitab_coordinates import compact,restore
from tableqa.hitab_serialization import restore_payload
from tableqa.hitab_teacher_context import prepare,answer
from tableqa.hitab_pipeline import qa_messages
from tableqa.models import ReplayModel
from tableqa.representation import restored_rows


class HiTabCoordinateTests(unittest.TestCase):
    def test_actual_plan_is_reversible_and_original_path_text_filter_executes(self):
        s=fixtures.HiTabAdapterTests().sample()
        operations=[{'op':'Select_key_rows','mode':'filter','column':'c3','cmp':'contains','value':'2021','type':'text'},
                    {'op':'Generate_key_rows_abstract'}]
        prep=prepare(s,ReplayModel([{'operations':operations}]),cfg())
        self.assertEqual(prep['status'],'prepared')
        payload=json.loads(prep['generation_trace'][0]['messages'][1]['content'])
        self.assertEqual(payload['header_values'],{})
        original=restore_payload(restore(payload,3),3)
        self.assertEqual(original['state']['rows'][2][:3],['2020',2,None])
        self.assertNotIn('requests textual descriptions',prep['generation_trace'][0]['messages'][0]['content'])
        pred=answer(s,prep,ReplayModel([{'answer':['2021']}]),cfg())
        self.assertEqual(pred['status'],'ok')
        self.assertEqual(pred['initial_messages'],qa_messages(s,restored_rows(s,prep)))
        for secret in ['ANSWER_SECRET','TARGET_SECRET','[ANSWER]']:
            self.assertNotIn(secret,str(prep['generation_trace']))

    def test_absent_header_values_are_kept_once_and_tampered_references_rejected(self):
        s=fixtures.HiTabAdapterTests().sample()
        prep=prepare(s,ReplayModel([{'operations':[
            {'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'2021','type':'text'},
            {'op':'Generate_key_rows_abstract'}]}]),cfg())
        old=json.loads(qa_messages(s,restored_rows(s,prep))[1]['content'])
        packed=compact(old,3)
        self.assertIn('r0:c1',packed['header_values'])
        self.assertEqual(restore(packed,3),old)
        bad=deepcopy(packed);bad['header_values'].pop('r0:c1')
        with self.assertRaisesRegex(ValueError,'Unknown header coordinate'):restore(bad,3)
        bad=deepcopy(packed);bad['header_values']['r3:c0']='2021'
        with self.assertRaisesRegex(ValueError,'duplicates a visible'):restore(bad,3)


if __name__=='__main__':unittest.main()
