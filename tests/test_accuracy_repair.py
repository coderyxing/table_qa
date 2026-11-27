"""修复协议的真实可见消息、共享预算、官方监督边界与阶段文件衔接。"""
from pathlib import Path
import tempfile
import unittest
import json

from tableqa.accuracy_repair import prepare,answer,official_qa_record
from tableqa.accuracy import prepare as old_prepare,answer as old_answer
from tableqa.core import TableState
from tableqa.data import example,digest,write_jsonl
from tableqa.models import ReplayModel
from tableqa.serialization import restore_view
from scripts.run_accuracy_study import cfg,source_hash
from scripts.run_accuracy_repair import infer,report
from scripts.run_representation_study import save,load


class AccuracyRepairTests(unittest.TestCase):
    def setUp(self):
        self.sample=example('tabfact','validation','q','t',['City','Count'],[['North',700]],
                            'North has count 700',1)
        self.ops={'operations':[{'op':'Generate_key_rows_abstract'}]}

    def test_R0_retains_original_prompt_and_R1_records_actual_array_input(self):
        original=old_prepare(self.sample,ReplayModel([self.ops]),cfg(),'baseline')
        control=prepare(self.sample,ReplayModel([self.ops]),cfg(),'R0')
        self.assertEqual(original['generation_trace'][0]['messages'],control['generation_trace'][0]['messages'])
        array=prepare(self.sample,ReplayModel([self.ops]),cfg(),'R1')
        payload=json.loads(array['generation_trace'][0]['messages'][1]['content'])
        self.assertIsInstance(payload['state']['rows'][0],list)
        self.assertEqual(restore_view(payload['state']),TableState.from_table(self.sample['table']).view(self.sample['table']['headers']))

    def test_task_prompt_is_single_task_without_reference_or_other_task_formats(self):
        s=dict(self.sample,dataset='fetaqa',task='freeform',reference='REFERENCE_SECRET')
        prep=prepare(s,ReplayModel([self.ops]),cfg(),'R2')
        pred=answer(s,prep,ReplayModel([{'answer':'North has count 700.'}]),cfg(),'R2')
        messages=pred['initial_messages']
        self.assertNotIn('REFERENCE_SECRET',str(messages))
        self.assertNotIn('flat JSON list',messages[0]['content'])
        self.assertNotIn('integer 1',messages[0]['content'])
        self.assertEqual(pred['status'],'ok')

    def test_repairs_are_shared_and_no_silent_string_coercion(self):
        s=dict(self.sample,dataset='fetaqa',task='freeform',reference='REFERENCE_SECRET')
        prep=prepare(s,ReplayModel(['{}',self.ops]),cfg(),'R2')
        pred=answer(s,prep,ReplayModel([{'answer':['not a string']}]),cfg(),'R2')
        self.assertEqual(pred['status'],'failed')
        self.assertEqual(pred['metrics']['repairs'],1)
        self.assertEqual(pred['metrics']['qa']['model_calls'],1)

    def test_official_training_is_separate_from_chain_supervision(self):
        s=dict(self.sample,split='train',reference=0)
        row=official_qa_record(s,cfg())
        self.assertFalse(row['teacher_chain_supervision'])
        self.assertEqual(json.loads(row['target']),{'answer':0})
        with self.assertRaises(ValueError):official_qa_record(self.sample,cfg())

    def test_replay_fixture_exercises_plan_qa_report_and_resume_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);s=self.sample
            baseline={'dataset':'tabfact','id':'q','task':'verification','status':'ok','answer':1,
                      'metrics':{'model_calls':2,'total_seconds':.1}}
            p={'phase':'development','dataset':'tabfact','source_hash':source_hash(),'samples_hash':digest([s]),
               'teacher_model':{'backend':'replay','responses':[{'ready':True},self.ops]},
               'qa_model':{'backend':'replay','responses':[{'ready':True},{'answer':1}]},
               'historical_baseline_hash':digest([baseline])}
            save(root/'protocol.json',p);write_jsonl(root/'samples.jsonl',[s])
            write_jsonl(root/'baseline/predictions.jsonl',[baseline])
            infer(root,['R2'],'plan');infer(root,['R2'],'qa')
            result=report(root,['R2'],None)
            self.assertTrue(result['fixture_only'])
            self.assertEqual(result['arms']['R2']['qa_success'],1)
            infer(root,['R2'],'plan')
            changed=dict(s,question='Changed input');write_jsonl(root/'samples.jsonl',[changed])
            with self.assertRaises(ValueError):infer(root,['R2'],'qa')


if __name__=='__main__':unittest.main()
