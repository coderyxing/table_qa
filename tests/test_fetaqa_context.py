"""章节标题须贯穿官方适配、计划、QA与训练，监督标签仍只在目标中。"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from scripts.prepare_accuracy_qa_pool import OfficialTrain
from scripts.run_accuracy_study import cfg
from tableqa.accuracy_repair import prepare, answer, official_qa_record
from tableqa.data import adapt, example, section_context, table_fingerprint, write_jsonl, digest
from tableqa.inference import public
from tableqa.models import ReplayModel
from tableqa.representation import restored_rows, evidence_messages
from tableqa.row_abstracts import summary_messages, qa_messages


class FeTaQAContextTests(unittest.TestCase):
    def fixture(self):
        return example('fetaqa','train','q','t',['Album','Sales'],[['A','10']],
                       'Describe the listed albums.','PRIVATE_REFERENCE',title='Albums',
                       section_title='Domestic acts',highlighted_cells=[[1,0]])

    def test_both_official_adapters_preserve_section_and_table_identity(self):
        raw = {'feta_id':42,'table_array':[['Album'],['A']], 'question':'Describe albums',
               'answer':'PRIVATE_REFERENCE','table_page_title':'Albums','table_section_title':'Domestic acts',
               'highlighted_cell_ids':[[1,0]],'other_private_field':'not public'}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root/'data').mkdir()
            path = root/'data/fetaQA-v1_train.jsonl'; write_jsonl(path,[raw])
            sample = adapt('fetaqa',path,'train')[0]
            self.assertEqual(sample,OfficialTrain('fetaqa',root).sample('42'))
            self.assertEqual(sample['section_title'],'Domestic acts')
            changed = deepcopy(sample); changed['section_title']='International acts'
            self.assertEqual(table_fingerprint(sample['table']),table_fingerprint(changed['table']))
            self.assertNotIn('other_private_field',sample)
        self.assertEqual(section_context({'dataset':'wikitq','section_title':'unrelated'}),{})
        self.assertEqual(section_context({'dataset':'fetaqa','section_title':None}),{})
        with self.assertRaisesRegex(ValueError,'string'):
            section_context({'dataset':'fetaqa','section_title':['invalid']})

    def test_actual_plan_qa_and_official_supervision_share_visible_context(self):
        sample = self.fixture()
        visible = public(sample)
        self.assertEqual(visible['section_title'],'Domestic acts')
        self.assertNotIn('reference',visible); self.assertNotIn('highlighted_cells',visible)
        prepared = prepare(sample,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg(),'R2')
        self.assertEqual(prepared['status'],'prepared')
        messages = prepared['generation_trace'][0]['messages']
        self.assertEqual(json.loads(messages[1]['content'])['section_title'],'Domestic acts')
        pred = answer(sample,prepared,ReplayModel([{'answer':'Album A sold 10 units.'}]),cfg(),'R2')
        record = official_qa_record(sample,cfg())
        self.assertEqual(record['public_context_protocol'],'fetaqa-page-section-v1')
        self.assertEqual(pred['public_context_protocol'],'fetaqa-page-section-v1')
        self.assertEqual(record['messages'],pred['initial_messages'])
        self.assertNotIn('PRIVATE_REFERENCE',str(messages)+str(record['messages']))
        self.assertIn('PRIVATE_REFERENCE',record['target'])
        rows = restored_rows(sample,prepared)
        for prompt in [evidence_messages(visible,rows,'table'),evidence_messages(visible,rows,'template'),
                       summary_messages(visible,rows),qa_messages(visible,[{'row_id':'r0','text':'Album A'}])]:
            self.assertEqual(json.loads(prompt[1]['content'])['section_title'],'Domestic acts')
            self.assertNotIn('PRIVATE_REFERENCE',str(prompt))

    def test_empty_evidence_keeps_context_and_new_method_cannot_mix_with_old(self):
        sample = self.fixture()
        operations = [{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'eq','value':'missing'},
                      {'op':'Generate_key_rows_abstract'}]
        prepared = prepare(sample,ReplayModel([{'operations':operations}]),cfg(),'R2')
        pred = answer(sample,prepared,ReplayModel([{'answer':'No listed albums match.'}]),cfg(),'R2')
        payload = json.loads(pred['initial_messages'][1]['content'])
        self.assertTrue(payload['empty_result']); self.assertEqual(payload['section_title'],'Domestic acts')
        record = official_qa_record(sample,cfg())
        without_section = deepcopy(sample); without_section.pop('section_title')
        self.assertEqual(record['training_method_hash'],official_qa_record(without_section,cfg())['training_method_hash'])
        from tableqa.accuracy_repair import METHOD,QA_BASE,QA_TASK,ARMS
        old_identity = digest({'method':METHOD,'group':'official-qa-only','dataset':'fetaqa',
                               'qa_rules':[QA_BASE,QA_TASK],'arm':ARMS['fetaqa']})
        self.assertNotEqual(record['training_method_hash'],old_identity)
