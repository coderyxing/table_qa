"""显式行ID仍是Select_key_rows：版本隔离、顺序、来源、回滚和真实入口。"""
import unittest
from copy import deepcopy

from tableqa.core import TableState, run_plan, ExecutionError
from tableqa.data import example
from tableqa.experiments import settings
from tableqa.inference import system_prompt
from tableqa.models import ReplayModel
from tableqa.operation_language import (FOUR_TYPES, FOUR_TYPES_ROW_IDS, OPERATION_TYPES,
    decode_operations, encode_operations, validate_task_operations, ROW_SYSTEM)
from tableqa.row_abstracts import predict_row_qa


class ExplicitRowsTests(unittest.TestCase):
    def sample(self):
        return example('wikitq', 'train', 'rows', 'synthetic', ['Athlete', 'Time'],
                       [['A', '4.0'], ['B', '4.0'], ['C', '5.0']], 'Who matched A?', ['B'])

    def test_versioned_codec_has_only_four_public_names_and_old_v2_rejects_rows(self):
        public = [{'op': 'Select_key_rows', 'mode': 'rows', 'row_ids': ['r1']},
                  {'op': 'Generate_key_rows_abstract'}]
        atomic = decode_operations(public, FOUR_TYPES_ROW_IDS)
        self.assertEqual(encode_operations(atomic, FOUR_TYPES_ROW_IDS), public)
        self.assertEqual(len(OPERATION_TYPES), 4)
        with self.assertRaises(ExecutionError):decode_operations(public, FOUR_TYPES)
        self.assertEqual(system_prompt('A4', operation_protocol=FOUR_TYPES), ROW_SYSTEM)

    def test_explicit_ids_preserve_current_sorted_order_not_parameter_order(self):
        source = self.sample();initial = TableState.from_table(source['table'])
        state, _ = run_plan(initial, [{'op': 'sort', 'column': 'c1', 'type': 'number', 'descending': True},
                                     {'op': 'select', 'mode': 'rows', 'row_ids': ['r0', 'r2']}])
        self.assertEqual(state.row_ids, ['r2', 'r0'])
        self.assertEqual(initial.row_ids, ['r0', 'r1', 'r2'])

    def test_selected_values_and_lineage_are_original_and_input_is_unchanged(self):
        initial = TableState.from_table(self.sample()['table']);before = initial.signature()
        state, _ = run_plan(initial, [{'op': 'select', 'mode': 'rows', 'row_ids': ['r1']}, {'op': 'abstract'}])
        self.assertEqual(state.rows, [{'c0': 'B', 'c1': '4.0'}])
        self.assertEqual(state.lineage['r1']['c0'], {'r1:c0'})
        self.assertEqual(state.evidence, {'r1:c0', 'r1:c1'})
        self.assertEqual(initial.signature(), before)

    def test_unknown_duplicate_and_malformed_ids_fail_without_mutating_input(self):
        initial = TableState.from_table(self.sample()['table']);before = initial.signature()
        for ids in (['r99'], ['r1', 'r1'], [True], [[]], 'r1', None):
            with self.subTest(ids=ids), self.assertRaises(ExecutionError):
                run_plan(initial, [{'op': 'select', 'mode': 'rows', 'row_ids': ids}])
            self.assertEqual(initial.signature(), before)

    def test_empty_selection_is_explicit_and_unknown_ids_fail_even_on_empty_state(self):
        initial = TableState.from_table(self.sample()['table'])
        empty, _ = run_plan(initial, [{'op': 'select', 'mode': 'rows', 'row_ids': []}])
        self.assertEqual(empty.row_ids, [])
        with self.assertRaises(ExecutionError):
            run_plan(empty, [{'op': 'select', 'mode': 'rows', 'row_ids': ['r0']}])

    def test_actual_preparation_uses_new_codec_and_cannot_inject_an_answer(self):
        source = self.sample();cfg = settings('A4', operation_protocol=FOUR_TYPES_ROW_IDS, compact=True)
        plan = {'operations': [{'op': 'Select_key_rows', 'mode': 'rows', 'row_ids': ['r1']},
                               {'op': 'Generate_key_rows_abstract'}]}
        result = predict_row_qa(source, ReplayModel([plan]), cfg, preparation_only=True)
        self.assertEqual(result['status'], 'prepared')
        self.assertEqual(result['operation_protocol'], FOUR_TYPES_ROW_IDS)
        self.assertEqual(result['operation_chain'], plan['operations'])
        self.assertEqual(result['trace'][0]['after']['row_ids'], ['r1'])
        with self.assertRaises(ExecutionError):
            validate_task_operations([{'op': 'answer', 'value': 'invented'}], 'short', FOUR_TYPES_ROW_IDS)

    def test_failed_block_rolls_back_a_prior_projection(self):
        initial = TableState.from_table(self.sample()['table']);before = initial.signature()
        with self.assertRaises(ExecutionError):
            run_plan(initial, [{'op': 'project', 'columns': ['c0']},
                               {'op': 'select', 'mode': 'rows', 'row_ids': ['r99']}])
        self.assertEqual(initial.signature(), before)

    def test_experimental_entry_keeps_original_qa_and_rejects_implicit_default_switch(self):
        from tableqa.explicit_rows import prepare, answer
        source = self.sample();cfg = settings('A4', operation_protocol=FOUR_TYPES_ROW_IDS, compact=True)
        plan = {'operations': [{'op': 'Select_key_rows', 'mode': 'rows', 'row_ids': ['r1']},
                               {'op': 'Generate_key_rows_abstract'}]}
        prep = prepare(source, ReplayModel([plan]), cfg)
        pred = answer(source, prep, ReplayModel([{'answer': ['B']}]), cfg)
        self.assertEqual(pred['status'], 'ok')
        self.assertEqual(pred['answer'], ['B'])
        self.assertNotIn('row_abstracts', pred['initial_messages'][1]['content'])
        with self.assertRaises(ValueError):
            prepare(source, ReplayModel([plan]), settings('A4', operation_protocol=FOUR_TYPES))


if __name__ == '__main__':
    unittest.main()
