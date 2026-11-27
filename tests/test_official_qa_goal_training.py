"""官方答案容量对照的续跑保护；不依赖真实GPU或假装完成训练。"""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tableqa.data import example,digest,write_jsonl
from scripts.run_accuracy_study import source_hash
from scripts.run_representation_study import save
from scripts.train_accuracy_qa import adapter_hash,entry_hash,evaluate,check
from scripts.wait_and_train_accuracy_qa import start_ticks


class OfficialQAGoalTrainingTests(unittest.TestCase):
    def setup_root(self,root):
        sample=example('tabfact','validation','q','t',['x'],[[1]],'x is 1',1)
        write_jsonl(root/'records.jsonl',[]);save(root/'train-config.json',{})
        save(root/'protocol.json',{'source_hash':source_hash(),'entry_sha256':entry_hash(),
            'records_hash':digest([]),'training_config_hash':digest({}),
            'evaluation_hashes':{'development':digest([sample])}})
        write_jsonl(root/'development/samples.jsonl',[sample])
        return sample

    def test_same_checkpoint_path_with_changed_weights_cannot_reuse_predictions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.setup_root(root)
            adapter=root/'checkpoint';save(adapter/'adapter_config.json',{'peft_type':'LORA'})
            (adapter/'adapter_model.safetensors').write_bytes(b'first fixture')
            identity=adapter_hash(str(adapter))
            write_jsonl(root/'development/selected/predictions.jsonl',[])
            save(root/'development/selected/metadata.json',{'adapter':str(adapter),'adapter_hash':identity})
            (adapter/'adapter_model.safetensors').write_bytes(b'changed fixture')
            with self.assertRaisesRegex(ValueError,'Adapter changed'):
                evaluate(root,'development','selected',str(adapter),None)

    def test_training_hyperparameters_are_bound_before_gpu_loading(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.setup_root(root);check(root)
            save(root/'train-config.json',{'learning_rate':999})
            with self.assertRaisesRegex(ValueError,'Training config changed'):check(root)

    def test_proc_identity_handles_spaces_and_parentheses_in_process_name(self):
        tail=['S']+['0']*18+['123456']+['0']*4
        with patch('pathlib.Path.read_text',return_value='42 (python (worker)) '+' '.join(tail)):
            self.assertEqual(start_ticks(42),'123456')


if __name__=='__main__':unittest.main()
