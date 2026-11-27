"""独立确认须复现已选方法的真实提示，并在生成前拒绝变更输入。"""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from scripts import run_independent_confirmation as entry
from scripts import run_accuracy_teacher_contract as r3
from scripts.run_accuracy_study import cfg
from scripts.run_representation_study import save
from tableqa.data import example, digest, write_jsonl
from tableqa.models import ReplayModel


class IndependentConfirmationTests(unittest.TestCase):
    def test_preflight_matches_r2_and_r3_and_keeps_reference_private(self):
        sample = example('wikitq','validation','q','table',['name'],[['A'],['B']],
                         'How many rows?', ['PRIVATE_REFERENCE'])
        for teacher in ['R2','R3']:
            with patch.object(entry,'dependency',return_value=r3):
                prepared = entry.prepare(sample,ReplayModel([{'operations':r3.GLOBAL_COUNT_OPS}]),teacher)
                self.assertEqual(prepared['status'],'prepared')
                self.assertEqual(entry.initial_messages(sample,teacher),prepared['generation_trace'][0]['messages'])
                self.assertNotIn('PRIVATE_REFERENCE',str(prepared['generation_trace']))
                pred = entry.qa(sample,prepared,ReplayModel([{'answer':['2']}]),teacher)
                self.assertEqual(pred['answer'],['2'])
                self.assertNotIn('PRIVATE_REFERENCE',str(pred['generation_trace']))

    def test_frozen_questions_and_adapter_bytes_are_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); adapter = root/'adapter'; adapter.mkdir()
            save(adapter/'adapter_config.json',{'fixture':True})
            (adapter/'adapter_model.safetensors').write_bytes(b'fixture')
            samples = [example('tabfact','validation','q','t',['name'],[['A']],'A exists',1)]
            write_jsonl(root/'samples.jsonl',samples)
            save(root/'protocol.json',{'source_hash':'frozen','code_hashes':{'entry':'frozen'},
                'samples_hash':digest(samples),'arms':{'base':{'qa_model':{'adapter':str(adapter)},
                'adapter_identity':entry.adapter_identity(adapter)}}})
            with patch.object(entry,'source_hash',return_value='frozen'), \
                 patch.object(entry,'code_hashes',return_value={'entry':'frozen'}):
                entry.inputs(root)
                (adapter/'adapter_model.safetensors').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError,'weights changed'):
                    entry.inputs(root)
                (adapter/'adapter_model.safetensors').write_bytes(b'fixture')
                samples[0]['question']='Changed question'
                write_jsonl(root/'samples.jsonl',samples)
                with self.assertRaisesRegex(ValueError,'questions changed'):
                    entry.inputs(root)
