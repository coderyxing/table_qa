"""相邻选择在当前行域原子执行；测试替身不代表模型学会关系推理。"""
import unittest
from copy import deepcopy

from tableqa.core import TableState, run_plan, ExecutionError
from tableqa.data import example
from tableqa.experiments import settings
from tableqa.inference import system_prompt
from tableqa.models import ReplayModel
from tableqa.operation_language import (FOUR_TYPES, FOUR_TYPES_ROW_IDS, FOUR_TYPES_RELATIVE,
    OPERATION_TYPES, ROW_SYSTEM, decode_operations, encode_operations)
from tableqa.row_abstracts import predict_row_qa


class RelativeRowTests(unittest.TestCase):
    def initial(self):
        return TableState.from_table({'headers': ['Name', 'Rank'],
                                     'rows': [['A', 3], ['B', 1], ['C', 2]]})

    def public(self, **overrides):
        return dict({'op': 'Select_key_rows', 'mode': 'relative',
                     'column': 'c0', 'value': 'B', 'offset': 1}, **overrides)

    def execute(self, public, initial=None):
        return run_plan(initial or self.initial(), decode_operations([public], FOUR_TYPES_RELATIVE))[0]

    def test_current_order_and_explicit_sorted_order_differ(self):
        self.assertEqual(self.execute(self.public()).row_ids, ['r2'])
        ordered, _ = run_plan(self.initial(), [{'op': 'sort', 'column': 'c1', 'type': 'number'}])
        self.assertEqual(self.execute(self.public(offset=-1, value='C'), ordered).row_ids, ['r1'])
        self.assertEqual(self.execute(self.public(offset=2), ordered).row_ids, ['r0'])

    def test_offsets_do_not_wrap_or_skip_blank_rows(self):
        self.assertEqual(self.execute(self.public(value='A', offset=-1)).row_ids, [])
        self.assertEqual(self.execute(self.public(value='C', offset=1)).row_ids, [])
        s=TableState.from_table({'headers':['Name'], 'rows':[['A'],[''],['B']]})
        self.assertEqual(self.execute(self.public(value='A'),s).rows, [{'c0':''}])

    def test_anchor_is_exact_casefolded_not_substring(self):
        self.assertEqual(self.execute(self.public(value='b')).row_ids, ['r2'])
        with self.assertRaises(ExecutionError):self.execute(self.public(value='B extra'))

    def test_ambiguous_missing_and_removed_anchor_fail_without_mutation(self):
        s=self.initial();before=deepcopy(s)
        for value in ['missing', '']:
            with self.assertRaises(ExecutionError):self.execute(self.public(value=value),s)
            self.assertEqual(s, before)
        duplicate=TableState.from_table({'headers':['Name'], 'rows':[['B'],['b']]})
        with self.assertRaises(ExecutionError):self.execute(self.public(),duplicate)
        removed,_=run_plan(s,[{'op':'filter','column':'c0','cmp':'ne','value':'B'}])
        with self.assertRaises(ExecutionError):self.execute(self.public(),removed)

    def test_no_resurrection_outside_current_domain(self):
        one,_=run_plan(self.initial(),[{'op':'filter','column':'c0','cmp':'eq','value':'B'}])
        self.assertEqual(self.execute(self.public(),one).rows, [])

    def test_invalid_offsets_and_unknown_fields_rejected_in_codec_and_executor(self):
        for value in [True, 0, 1.0, '1', None]:
            with self.subTest(offset=value), self.assertRaises(ExecutionError):
                self.execute(self.public(offset=value))
            with self.assertRaises(ExecutionError):
                run_plan(self.initial(),[{'op':'select','mode':'relative','column':'c0','value':'B','offset':value}])
        with self.assertRaises(ExecutionError):self.execute(self.public(answer='C'))

    def test_version_isolation_roundtrip_and_four_names(self):
        p=self.public();ops=decode_operations([p],FOUR_TYPES_RELATIVE)
        self.assertEqual(encode_operations(ops,FOUR_TYPES_RELATIVE),[p])
        self.assertEqual(len(OPERATION_TYPES),4)
        for protocol in [FOUR_TYPES,FOUR_TYPES_ROW_IDS]:
            with self.assertRaises(ExecutionError):decode_operations([p],protocol)
        self.assertEqual(system_prompt('A4',operation_protocol=FOUR_TYPES),ROW_SYSTEM)
        self.assertIn('offset',system_prompt('A4',operation_protocol=FOUR_TYPES_RELATIVE))

    def test_dependencies_lineage_evidence_and_atomic_rollback(self):
        s=self.initial();before=deepcopy(s)
        with self.assertRaises(ExecutionError):
            run_plan(s,[{'op':'project','columns':['c1']},
                        *decode_operations([self.public()],FOUR_TYPES_RELATIVE)])
        self.assertEqual(s,before)
        out=self.execute(self.public())
        self.assertEqual(out.lineage['r2']['c1'],{'r2:c1'})
        self.assertTrue({'r0:c0','r1:c0','r2:c0'} <= out.evidence)
        self.assertEqual(s,before)

    def test_real_preparation_entry_and_reference_isolation(self):
        sample=example('wikitq','train','synthetic-relative','synthetic',
                       ['Name','Rank'],[['A',3],['B',1],['C',2]],'Who is next after B?', ['GOLD_SECRET'])
        cfg=settings('A4',operation_protocol=FOUR_TYPES_RELATIVE,compact=True)
        plan={'operations':[self.public(),{'op':'Generate_key_rows_abstract'}]}
        result=predict_row_qa(sample,ReplayModel([plan]),cfg,preparation_only=True)
        self.assertEqual(result['status'],'prepared')
        self.assertEqual(result['trace'][0]['after']['row_ids'],['r2'])
        self.assertNotIn('GOLD_SECRET',str(result['generation_trace'][0]['messages']))

    def test_r2_entry_preserves_qa_and_rejects_other_method(self):
        from tableqa.relative_rows import prepare, answer
        from tableqa.accuracy_repair import qa_messages
        from tableqa.accuracy import ARMS
        from tableqa.row_abstracts import source_rows
        from tableqa.inference import public
        sample=example('wikitq','train','relative-r2','synthetic',
                       ['Name','Rank'],[['A',3],['B',1],['C',2]],'Who is next after B?', ['C'])
        cfg=settings('A4',operation_protocol=FOUR_TYPES_RELATIVE,compact=True)
        plan={'operations':[self.public(),{'op':'Generate_key_rows_abstract'}]}
        p=prepare(sample,ReplayModel([plan]),cfg)
        q=answer(sample,p,ReplayModel([{'answer':['C']}]),cfg)
        state,_=run_plan(TableState.from_table(sample['table']),p['operations'])
        expected=qa_messages(sample,source_rows(public(sample),state,p['operations']),ARMS['wikitq'])
        self.assertEqual(q['initial_messages'],expected)
        self.assertEqual(q['answer'],['C'])
        self.assertFalse(q['teacher_chain_approved'])
        p['method_hash']='another-method'
        with self.assertRaises(ValueError):answer(sample,p,None,cfg)


if __name__=='__main__':unittest.main()
