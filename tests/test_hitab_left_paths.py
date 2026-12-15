"""多路径组必须显式分组，不能放宽旧AND或复活删除行。"""
from copy import deepcopy
import unittest

from tableqa.core import ExecutionError, TableState, run_plan
from tableqa.hitab_left_nodes import select_left_nodes
from tableqa.hitab_left_paths import select_left_paths
from tests.test_hitab_left_nodes import sample


class LeftPathTests(unittest.TestCase):
    def setUp(self):
        self.sample = sample(); self.state = TableState.from_table(self.sample['table'])

    def test_explicit_alternatives_preserve_and_within_groups_and_original_types(self):
        before = deepcopy(self.state.signature())
        paths = [['r1:c0', 'r2:c0'], ['r4:c0', 'r5:c0']]
        result, audit = select_left_paths(self.sample, self.state, paths)
        self.assertEqual(result.row_ids, ['r2', 'r5'])
        self.assertIs(type(result.rows[0]['c1']), int); self.assertEqual(result.rows[0]['c1'], 0)
        self.assertIs(result.rows[1]['c1'], False)
        self.assertEqual(result.lineage['r5']['c1'], {'r5:c1'})
        self.assertEqual(self.state.signature(), before)
        self.assertFalse(audit['model_protocol_registered']); self.assertFalse(audit['training_approved'])
        self.assertNotIn('PRIVATE', str(audit))

    def test_original_flat_and_remains_legal_empty_not_implicitly_repaired(self):
        old, _ = select_left_nodes(self.sample, self.state, ['r1:c0', 'r5:c0'])
        self.assertEqual(old.row_ids, [])
        new, _ = select_left_paths(self.sample, self.state, [['r1:c0', 'r5:c0'], ['r4:c0', 'r5:c0']])
        self.assertEqual(new.row_ids, ['r5'])

    def test_overlap_and_duplicate_groups_do_not_duplicate_rows_or_remove_parents(self):
        result, audit = select_left_paths(self.sample, self.state, [['r4:c0'], ['r5:c0'], ['r4:c0']])
        self.assertEqual(result.row_ids, ['r4', 'r5', 'r6'])
        self.assertEqual(len(audit['clause_audits']), 3)
        self.assertEqual(result.rows[-1]['c1'], '')

    def test_never_restores_rows_deleted_from_current_domain(self):
        state, _ = run_plan(self.state, [{'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'males'}])
        result, _ = select_left_paths(self.sample, state, [['r2:c0'], ['r4:c0']])
        self.assertEqual(result.row_ids, [])
        self.assertEqual(state.row_ids, ['r1'])

    def test_invalid_later_group_rolls_back_all_and_missing_metadata_is_rejected(self):
        before = deepcopy(self.state.signature())
        with self.assertRaises(ExecutionError) as raised:
            select_left_paths(self.sample, self.state, [['r1:c0'], ['r99:c0']])
        self.assertEqual(raised.exception.clause_index, 1)
        self.assertEqual(self.state.signature(), before)
        no_paths, _ = run_plan(self.state, [{'op': 'project', 'columns': ['c0', 'c1']}])
        with self.assertRaises(ExecutionError):
            select_left_paths(self.sample, no_paths, [['r1:c0']])

    def test_explicit_group_shape_required_and_no_new_evidence_when_disabled(self):
        for value in ([], [[]], ['r1:c0'], {'paths': [['r1:c0']]}):
            with self.assertRaises(ExecutionError):
                select_left_paths(self.sample, self.state, value)
        result, audit = select_left_paths(self.sample, self.state, [['r4:c0']], track_evidence=False)
        self.assertEqual(result.evidence, self.state.evidence)
        self.assertEqual(audit['read_cells'], [])
