"""教师候选的阶段衔接、恢复绑定及固定QA适配器保护。"""
import tempfile
from pathlib import Path
import unittest
from tests import test_hitab as fixtures
from scripts.run_hitab_teacher_context import infer,adapter_hash,sha
from scripts.run_accuracy_study import source_hash
from scripts.run_representation_study import save,load,filename
from tableqa.data import digest,write_jsonl


class HiTabTeacherStudyTests(unittest.TestCase):
    def test_new_plan_runs_with_fixed_qa_and_resume_rejects_adapter_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);sample=fixtures.HiTabAdapterTests().sample()
            adapter=root/'adapter';adapter.mkdir()
            (adapter/'adapter_config.json').write_text('{}')
            (adapter/'adapter_model.safetensors').write_bytes(b'fixture only')
            protocol={'source_hash':source_hash(),'entry_sha256':sha(Path(__file__).parents[1]/'scripts/run_hitab_teacher_context.py'),
                'samples_hash':digest([sample]),'qa_adapter_identity':adapter_hash(adapter),
                'teacher_model':{'backend':'replay','model':'fixture','responses':[{'ready':True},
                    {'operations':[{'op':'Generate_key_rows_abstract'}]}]},
                'qa_model':{'backend':'replay','model':'fixture','adapter':str(adapter),
                            'responses':[{'ready':True},{'answer':[2]}]},
                'teacher_identity':{'files':{}},'qa_base_identity':{'files':{}}}
            save(root/'protocol.json',protocol);write_jsonl(root/'samples.jsonl',[sample])
            infer(root,'plan');infer(root,'qa')
            pred=load(root/'qa'/filename(0,sample))['value']
            self.assertEqual(pred['status'],'ok')
            self.assertEqual(pred['answer'],[2])
            self.assertEqual(load(root/'progress.json')['n'],1)
            infer(root,'qa')
            (adapter/'adapter_model.safetensors').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'QA adapter changed'):infer(root,'qa')


if __name__=='__main__':unittest.main()
