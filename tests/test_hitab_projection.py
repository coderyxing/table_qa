"""新投影只保护派生元数据，不能隐藏原表必要列遗漏或修改旧语义。"""
from copy import deepcopy
import unittest
from tableqa.core import ExecutionError, TableState, run_plan
from tableqa.hitab_projection import compile_projection, execute_projection
from tests.test_hitab_left_nodes import sample


class ProtectedProjectionTests(unittest.TestCase):
    def test_original_cells_rows_and_metadata_survive_with_explicit_audit(self):
        s = sample(); before = deepcopy(s)
        state, trace, audit = execute_projection(s, {'op': 'Delete_unrelated_column', 'keep_columns': ['c0', 'c1']})
        self.assertEqual(state.signature(), TableState.from_table(s['table']).signature())
        self.assertEqual(audit['requested_columns'], ['c0', 'c1'])
        self.assertEqual(audit['automatically_retained_metadata'], ['c2', 'c3'])
        self.assertEqual(trace[0]['protected_projection_audit'], audit)
        self.assertFalse(audit['old_v2_plan_repaired']); self.assertFalse(audit['training_approved'])
        self.assertEqual(s, before)

    def test_missing_raw_axis_still_fails_without_silently_adding_it(self):
        s = sample(); before = deepcopy(s)
        with self.assertRaisesRegex(ExecutionError, 'Missing original left-axis columns: c0'):
            execute_projection(s, {'op': 'Delete_unrelated_column', 'keep_columns': ['c1']})
        self.assertEqual(s, before)

    def test_unknown_parameters_nonprojection_and_unknown_ids_are_rejected(self):
        for op in ({'op': 'Delete_unrelated_column', 'columns': ['c0', 'c1']},
                   {'op': 'Delete_unrelated_column', 'keep_columns': ['c0', 'c999']},
                   {'op': 'Generate_key_rows_abstract'}):
            with self.assertRaises((ExecutionError, ValueError)):
                compile_projection(sample(), op)

    def test_explicit_metadata_is_idempotent_and_measure_columns_are_not_added(self):
        atomic, audit = compile_projection(sample(), {'op': 'Delete_unrelated_column', 'keep_columns': ['c0', 'c2', 'c3']})
        self.assertEqual(atomic['columns'], ['c0', 'c2', 'c3'])
        self.assertEqual(audit['automatically_retained_metadata'], [])
        self.assertNotIn('c1', atomic['columns'])

    def test_tampered_structure_fails_and_reference_is_not_read(self):
        s = sample(); other = deepcopy(s); other['reference'] = ['PRIVATE']; other['question'] = 'Another question'
        op = {'op': 'Delete_unrelated_column', 'keep_columns': ['c0', 'c1']}
        self.assertEqual(compile_projection(s, op), compile_projection(other, op))
        other['table']['rows'][0][2] = 'tampered'
        with self.assertRaises(ValueError):
            compile_projection(other, op)

    def test_original_core_projection_semantics_are_unchanged(self):
        s = sample(); initial = TableState.from_table(s['table'])
        old, _ = run_plan(initial, [{'op': 'project', 'columns': ['c0', 'c1']}])
        self.assertEqual(old.columns, ['c0', 'c1'])
        self.assertEqual(initial.columns, ['c0', 'c1', 'c2', 'c3'])
