"""公开章节干预只新增字段，空标题等同旧提示，标签不得进入模型。"""
import json
import unittest
from tableqa.data import example
from tableqa.accuracy_repair import prepare as original_prepare, answer as original_answer
from tableqa.full_context_study import prepare,answer
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg


class FullContextStudyTests(unittest.TestCase):
    def sample(self):
        return example('fetaqa','validation','q','t',['Year','Result'],[['2020','won']],
                       'What happened?','REFERENCE_SECRET',title='A club',highlighted_cells=['ORACLE_SECRET'])

    def test_empty_context_is_old_prompt_and_public_field_is_the_only_change(self):
        s=self.sample();ops={'operations':[{'op':'Generate_key_rows_abstract'}]}
        old=original_prepare(s,ReplayModel([ops]),cfg(),'R2')
        none=prepare(s,ReplayModel([ops]),cfg(),None)
        self.assertEqual(old['generation_trace'][0]['messages'],none['generation_trace'][0]['messages'])
        new=prepare(s,ReplayModel([ops]),cfg(),'Cup results')
        a=old['generation_trace'][0]['messages'];b=new['generation_trace'][0]['messages']
        self.assertEqual(a[0],b[0]);payload=json.loads(b[1]['content'])
        self.assertEqual(payload.pop('section_title'),'Cup results')
        self.assertEqual(payload,json.loads(a[1]['content']))
        pred=answer(s,new,ReplayModel([{'answer':'The club won in 2020.'}]),cfg(),'Cup results')
        visible=str(new['generation_trace'])+str(pred['initial_messages'])
        self.assertIn('Cup results',visible)
        for secret in ['REFERENCE_SECRET','ORACLE_SECRET']:self.assertNotIn(secret,visible)

    def test_shared_repair_and_reject_non_public_context_types(self):
        s=self.sample();ops={'operations':[{'op':'Generate_key_rows_abstract'}]}
        prep=prepare(s,ReplayModel(['{}',ops]),cfg(),'Cup')
        pred=answer(s,prep,ReplayModel([{'answer':['invalid']}]),cfg(),'Cup')
        self.assertEqual(pred['status'],'failed')
        self.assertEqual(pred['metrics']['repairs'],1)
        self.assertEqual(pred['metrics']['qa']['model_calls'],1)
        with self.assertRaisesRegex(ValueError,'string or null'):
            prepare(s,ReplayModel([ops]),cfg(),{'reference':'secret'})


if __name__=='__main__':unittest.main()
