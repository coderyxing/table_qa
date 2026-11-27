"""固定链的上下文诊断须只改章节字段，并保留原失败与修复预算。"""
import json
import unittest
from tableqa.context_study import messages, answer_with_section
from tableqa.data import example
from tableqa.models import ReplayModel
from tableqa.accuracy_repair import prepare, qa_messages
from tableqa.representation import restored_rows
from scripts.run_accuracy_study import cfg


class ContextStudyTests(unittest.TestCase):
    def test_only_section_field_changes_and_reference_stays_private(self):
        s=example('fetaqa','validation','q','t',['Name'],[['A']],'Describe','PRIVATE',title='Awards')
        prep=prepare(s,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg(),'R2')
        rows=restored_rows(s,prep)
        baseline=qa_messages(s,rows,'table')
        candidate=messages(s,rows,'table','Domestic awards')
        self.assertEqual(candidate[0],baseline[0])
        payload=json.loads(candidate[1]['content']);self.assertEqual(payload.pop('section_title'),'Domestic awards')
        self.assertEqual(payload,json.loads(baseline[1]['content']))
        self.assertNotIn('PRIVATE',str(candidate))
        self.assertEqual(messages(s,rows,'table',''),baseline)
        pred=answer_with_section(s,prep,ReplayModel([{'answer':'A won a domestic award.'}]),cfg(),'Domestic awards')
        self.assertEqual(pred['initial_messages'],candidate)

    def test_failed_preparation_still_fails_without_model_call(self):
        s=example('fetaqa','validation','q','t',['Name'],[['A']],'Describe','PRIVATE')
        settings=cfg();settings.max_repairs=0
        prep=prepare(s,ReplayModel([{'operations':[{'op':'Unknown'}]}]),settings,'R2')
        self.assertEqual(prep['status'],'failed')
        pred=answer_with_section(s,prep,ReplayModel([]),settings,'Domestic awards')
        self.assertEqual(pred['status'],'failed');self.assertEqual(pred['generation_trace'],[])
