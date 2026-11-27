"""冻结教师链回接适配器的续跑、失败分母和验收门槛，不模拟真实提分。"""
import tempfile
from pathlib import Path
import unittest

from scripts.evaluate_accuracy_qa_pipeline import evaluate_group,verified_b0
from scripts.run_representation_study import load,save
from scripts.run_accuracy_study import cfg
from tableqa.data import example,read_jsonl
from tableqa.models import ReplayModel
from tableqa.row_abstracts import predict_row_qa


class AccuracyQAPipelineTests(unittest.TestCase):
    def source(self):
        return example('wikitq','validation','q','t',['Name'],[['A']],'Which name?',['REFERENCE_SECRET'])

    def test_same_teacher_qa_is_reference_isolated_and_rejects_changed_weights(self):
        s=self.source();p=predict_row_qa(s,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg(),preparation_only=True)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);protocol={'adapter':'same-path','adapter_hash':'original'}
            evaluate_group(root,'development','selected',[s],[p],ReplayModel([{'answer':['A']}]),protocol)
            pred=read_jsonl(root/'development/selected/predictions.jsonl')[0]
            self.assertEqual(pred['answer'],['A'])
            self.assertNotIn('REFERENCE_SECRET',str(pred['generation_trace']))
            protocol['adapter_hash']='different bytes at same path'
            with self.assertRaisesRegex(ValueError,'resume differs'):
                evaluate_group(root,'development','selected',[s],[p],ReplayModel([]),protocol)

    def test_failed_teacher_remains_in_predictions_without_a_qa_call(self):
        s=self.source();p=predict_row_qa(s,ReplayModel(['{}','{}']),cfg(),preparation_only=True)
        self.assertEqual(p['status'],'failed')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            evaluate_group(root,'fresh-confirmation','base',[s],[p],ReplayModel([]),{})
            rows=read_jsonl(root/'fresh-confirmation/base/predictions.jsonl')
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['status'],'failed')
            self.assertEqual(rows[0]['metrics']['qa']['model_calls'],0)
            self.assertEqual(load(root/'progress.json')['index'],1)

    def test_training_success_alone_does_not_authorize_pipeline_evaluation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);save(root/'workflow-status.json',{'state':'official_qa_complete'})
            save(root/'verification-status.json',{'state':'verifying_official_qa'})
            with self.assertRaisesRegex(ValueError,'verification incomplete'):verified_b0(root)
            report=root/'report.json';save(report,{'passed':False})
            save(root/'verification-status.json',{'state':'verified','report':str(report)})
            with self.assertRaisesRegex(ValueError,'verification failed'):verified_b0(root)


if __name__=='__main__':unittest.main()
