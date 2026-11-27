"""验证当前选择复用已评测控制组，且不会意外调用模型摘要。"""
import json
from pathlib import Path
import unittest

from tableqa.data import example
from tableqa.experiments import settings
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES
from tableqa.representation import evidence_messages, restored_rows
from tableqa.row_abstracts import predict_row_qa
from scripts.run_selected_representation import answer_selected, selected_arm


class SelectedRepresentationTests(unittest.TestCase):
    def setUp(self):
        self.policy=json.loads((Path(__file__).resolve().parents[1]/'configs/active_method.json').read_text(encoding='utf-8'))
        self.cfg=settings('A4',operation_protocol=FOUR_TYPES,compact=True,max_repairs=1)

    def sample(self,dataset):
        return example(dataset,'validation','dev','t',['City','Count'],
                       [['A',2],['B',3]],'Which cities?',['REFERENCE_SECRET'])

    def test_selected_controls_use_exact_original_messages_without_summary(self):
        # 一个计划调用加一个 QA 调用；没有模型摘要调用，也不读取参考答案。
        for dataset,arm,answer in [('wikitq','template',['A','B']),
                                   ('tabfact','template',1),('fetaqa','table','A and B.')]:
            with self.subTest(dataset=dataset):
                sample=self.sample(dataset)
                prep=predict_row_qa(sample,ReplayModel([{'operations':[
                    {'op':'Generate_key_rows_abstract'}]}]),self.cfg,preparation_only=True)
                self.assertEqual(prep['metrics']['phase_calls'],{'plan':1})
                result=answer_selected(sample,prep,ReplayModel([{'answer':answer}]),self.cfg,self.policy)
                self.assertEqual(result['status'],'ok')
                self.assertEqual(result['arm'],arm)
                self.assertEqual(result['metrics']['model_calls'],2)
                self.assertEqual(result['initial_messages'],evidence_messages(sample,restored_rows(sample,prep),arm))
                self.assertNotIn('REFERENCE_SECRET',str(result['generation_trace']))
                self.assertFalse(result['model_summary_enabled'])
                self.assertFalse(result['training_approved'])
                self.assertIsNone(result['summary_hash'])

    def test_common_failure_is_preserved_without_qa(self):
        sample=self.sample('wikitq')
        prep=predict_row_qa(sample,ReplayModel(['{}','{}']),self.cfg,preparation_only=True)
        result=answer_selected(sample,prep,ReplayModel([]),self.cfg,self.policy)
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['metrics']['qa']['model_calls'],0)

    def test_model_arm_and_unknown_datasets_fail_closed(self):
        sample=self.sample('wikitq')
        for policy in [dict(self.policy,model_summary_enabled=True),
                       dict(self.policy,representations={'wikitq':'model'})]:
            with self.assertRaises(ValueError):selected_arm(sample,policy)
        with self.assertRaises(KeyError):selected_arm({'dataset':'unknown'},self.policy)


if __name__=='__main__':unittest.main()
