"""验证门槛后的真实文件流，避免仅测试内部函数而遗漏阶段衔接。"""
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from tableqa.data import example,read_jsonl,digest,write_jsonl
from scripts.run_representation_study import save,load
from scripts.run_accuracy_training import freeze,expand


class AccuracyWorkflowTests(unittest.TestCase):
    def test_train_freeze_has_exact_pilot_and_nested_expansion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);confirmation=root/'confirmation';dev=root/'dev';target=root/'train'
            save(confirmation/'adoption.json',{'eligible_for_training_pilot':True,'candidate':'A','dataset':'tabfact'})
            save(confirmation/'protocol.json',{'dataset':'tabfact'})
            write_jsonl(confirmation/'samples.jsonl',[]);write_jsonl(dev/'samples.jsonl',[])
            samples=[example('tabfact','train',str(i),str(i),['x'],[[i]],'Is x positive?',1) for i in range(500)]
            write_jsonl(root/'candidates.jsonl',samples)
            args=SimpleNamespace(confirmation=confirmation,development=dev,root=target,
                                 candidates=root/'candidates.jsonl',output=root/'expanded')
            freeze(args)
            pilot=read_jsonl(target/'samples.jsonl');all_sources=read_jsonl(target/'all-sources.jsonl')
            self.assertEqual(len(pilot),100)
            self.assertEqual(len(all_sources),500)
            self.assertEqual(pilot,all_sources[:100])
            self.assertEqual(load(target/'protocol.json')['samples_hash'],digest(pilot))
            save(target/'pilot-gate.json',{'expansion_allowed':False})
            with self.assertRaises(ValueError):expand(args)
            save(target/'pilot-gate.json',{'expansion_allowed':True})
            expand(args)
            self.assertEqual(read_jsonl(args.output/'samples.jsonl'),all_sources)
            self.assertEqual(read_jsonl(target/'samples.jsonl'),pilot)


if __name__=='__main__':unittest.main()
