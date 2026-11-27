"""扩量入口的来源前缀和冻结编排保护，不执行GPU训练。"""
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from scripts.run_accuracy_qa_scale import validate_pool,checked,file_hash
from scripts.run_representation_study import save,load
from tableqa.data import write_jsonl,digest


class AccuracyQAScaleTests(unittest.TestCase):
    def pool(self,root):
        ds='tabfact';pool=root/'pool';previous=root/'previous'
        samples=[{'dataset':ds,'id':str(i),'split':'train','reference':i%2} for i in range(4096)]
        records=[{'id':str(i),'teacher_chain_supervision':False,'target':str(i%2)} for i in range(4096)]
        write_jsonl(pool/ds/'source-samples.jsonl',samples);write_jsonl(pool/ds/'records.jsonl',records)
        write_jsonl(previous/ds/'source-samples.jsonl',samples[:512]);write_jsonl(previous/ds/'records.jsonl',records[:512])
        save(pool/ds/'protocol.json',{'n':4096,'sources_hash':digest(samples),'records_hash':digest(records)})
        return pool,previous,samples,records

    def test_scaling_keeps_actual_512_sources_and_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            pool,old,sources,records=self.pool(Path(tmp));validate_pool(pool,'tabfact',old)
            records[0]['target']='changed'
            write_jsonl(old/'tabfact/records.jsonl',records[:512])
            with self.assertRaisesRegex(ValueError,'512 target prefix'):validate_pool(pool,'tabfact',old)

    def test_pool_hash_does_not_allow_non_train_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            pool,old,sources,records=self.pool(Path(tmp));sources[-1]['split']='validation'
            write_jsonl(pool/'tabfact/source-samples.jsonl',sources)
            p=load(pool/'tabfact/protocol.json');p['sources_hash']=digest(sources);save(pool/'tabfact/protocol.json',p)
            with self.assertRaisesRegex(ValueError,'Non-train'):validate_pool(pool,'tabfact',old)

    def test_orchestrator_change_rejected_before_model_loading(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);save(root/'wikitq/protocol.json',{'orchestrator_sha256':'different code'})
            helper=SimpleNamespace(check=lambda folder:load(folder/'protocol.json'))
            with self.assertRaisesRegex(ValueError,'orchestrator changed'):
                checked(SimpleNamespace(root=root),'wikitq',helper)


if __name__=='__main__':unittest.main()
