"""FeTaQA最终确认需绑定公开提示、题目和两个实际适配器。"""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts import run_fetaqa_confirmation as entry
from scripts.run_accuracy_study import cfg
from scripts.run_representation_study import save
from tableqa.accuracy_repair import prepare
from tableqa.data import example,digest,write_jsonl
from tableqa.models import ReplayModel


class FeTaQAConfirmationTests(unittest.TestCase):
    def test_preflight_matches_actual_r2_and_excludes_reference(self):
        s=example('fetaqa','validation','q','t',['City'],[['North']],'Describe the city.','PRIVATE_REFERENCE',title='Cities')
        p=prepare(s,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg(),'R2')
        self.assertEqual(entry.initial_messages(s),p['generation_trace'][0]['messages'])
        self.assertNotIn('PRIVATE_REFERENCE',str(entry.initial_messages(s)))

    def test_both_adapters_and_questions_are_checked_before_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);arms={}
            for name in ['base','selected']:
                path=root/name;path.mkdir()
                save(path/'adapter_config.json',{'fixture':name})
                (path/'adapter_model.safetensors').write_bytes(name.encode())
                arms[name]={'qa_model':{'adapter':str(path)},'adapter_identity':entry.adapter_identity(path)}
            samples=[example('fetaqa','validation','q','t',['City'],[['North']],'Describe.','PRIVATE')]
            write_jsonl(root/'samples.jsonl',samples)
            save(root/'protocol.json',{'source_hash':'fixed','code_hashes':{},'samples_hash':digest(samples),'arms':arms})
            with patch.object(entry,'source_hash',return_value='fixed'),patch.object(entry,'code_hashes',return_value={}):
                entry.inputs(root)
                (root/'selected/adapter_model.safetensors').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError,'weights changed'):entry.inputs(root)
                (root/'selected/adapter_model.safetensors').write_bytes(b'selected')
                samples[0]['question']='Changed';write_jsonl(root/'samples.jsonl',samples)
                with self.assertRaisesRegex(ValueError,'samples changed'):entry.inputs(root)
