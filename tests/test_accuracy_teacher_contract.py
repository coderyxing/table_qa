"""新提示的合成示例必须真实执行；预算预检必须等于实际可见首轮。"""
import unittest
import tempfile
from pathlib import Path
from scripts.run_accuracy_teacher_contract import GLOBAL_COUNT_OPS,prepare,initial_messages,rules,qa_answer,METHOD
from scripts.run_accuracy_study import cfg
from tableqa.core import TableState,run_plan
from tableqa.operation_language import decode_operations,FOUR_TYPES
from tableqa.data import example
from tableqa.models import ReplayModel


class AccuracyTeacherContractTests(unittest.TestCase):
    def test_global_count_is_records_not_groups_and_empty_count_is_zero(self):
        ops=decode_operations(GLOBAL_COUNT_OPS,FOUR_TYPES)
        for rows,n in [([['A'],['A'],['B']],3),([],0),([[None],['A']],2)]:
            state,_=run_plan(TableState.from_table({'headers':['Name'],'rows':rows}),ops)
            self.assertEqual(state.rows,[{'total':n}]);self.assertTrue(state.abstracts_ready)
            self.assertFalse(state.answered)

    def test_preflight_is_actual_first_prompt_without_reference(self):
        s=example('wikitq','validation','q','t',['Name'],[['A'],['B']],'How many records?',['REFERENCE_SECRET'])
        pred=prepare(s,ReplayModel([{'operations':GLOBAL_COUNT_OPS}]),cfg())
        self.assertEqual(pred['status'],'prepared')
        self.assertEqual(initial_messages(s,cfg()),pred['generation_trace'][0]['messages'])
        self.assertNotIn('REFERENCE_SECRET',str(pred['generation_trace']))

    def test_freeform_does_not_receive_count_demo(self):
        self.assertNotIn('Synthetic table',rules('freeform'))
        self.assertIn('Keep descriptive columns',rules('freeform'))

    def test_new_teacher_identity_keeps_exact_existing_qa_prompt(self):
        from tableqa.accuracy_repair import answer
        s=example('wikitq','validation','q','t',['Name'],[['A'],['B']],'How many records?',['REFERENCE_SECRET'])
        prep=prepare(s,ReplayModel([{'operations':GLOBAL_COUNT_OPS}]),cfg())
        old=answer(s,prep,ReplayModel([{'answer':['2']}]),cfg(),'R2')
        new=qa_answer(s,prep,ReplayModel([{'answer':['2']}]),cfg())
        self.assertEqual(new['method'],METHOD);self.assertEqual(new['qa_preset'],'R2')
        self.assertEqual(new['initial_messages'],old['initial_messages'])
        self.assertEqual(new['qa_method_hash'],old['method_hash'])
        self.assertNotEqual(new['method_hash'],old['method_hash'])

    def test_same_adapter_path_changed_bytes_are_rejected_before_loading_models(self):
        from scripts.run_accuracy_teacher_contract import inputs,adapter_hash,file_hash
        from scripts.run_accuracy_study import source_hash
        from scripts.run_representation_study import save
        from tableqa.data import write_jsonl,digest
        import scripts.run_accuracy_teacher_contract as entry
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);adapter=root/'adapter';adapter.mkdir()
            save(adapter/'adapter_config.json',{'fixture':True});(adapter/'adapter_model.safetensors').write_bytes(b'fixture weights')
            write_jsonl(root/'samples.jsonl',[])
            save(root/'protocol.json',{'source_hash':source_hash(),'entry_sha256':file_hash(Path(entry.__file__)),
                'samples_hash':digest([]),'qa_model':{'adapter':str(adapter)},'qa_adapter_hash':adapter_hash(adapter)})
            inputs(root)
            (adapter/'adapter_model.safetensors').write_bytes(b'different fixture weights')
            with self.assertRaisesRegex(ValueError,'weights changed'):inputs(root)


if __name__=='__main__':unittest.main()
