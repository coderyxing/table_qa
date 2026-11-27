"""冗余声明不误拒，真正缺失仍需声明；脏数据、回滚和旧版本不放宽。"""
from copy import deepcopy
import unittest

from tableqa.component_policy import execute_policy_groupby, parse_policy_component
from tableqa.mixed_component import execute_mixed_groupby
from tableqa.core import TableState, ExecutionError
from tableqa.component_chain import run_component_chain
from tests.test_mixed_component import operation, spec


class ComponentPolicyTests(unittest.TestCase):
    def test_redundant_zero_does_not_change_computation_or_copy_provenance(self):
        state = TableState.from_table({'headers': ['Record'], 'rows': [['8–3'], ['11–4–1']]})
        original = deepcopy(state)
        op = operation()
        op['aggregations'][1]['component']['missing_value'] = 0
        frozen = deepcopy(op)
        result, audit = execute_policy_groupby(state, op)
        expected, _ = execute_mixed_groupby(state, operation())
        self.assertEqual(result, expected)
        self.assertEqual(audit['redundant_missing_value_outputs'], ['losses'])
        losses = [x for x in audit['extractions'] if x['output_column'] == 'losses']
        self.assertTrue(all(x['copy_verified'] and x['value_origin'] == 'copied_component' for x in losses))
        self.assertTrue(all(x['redundant_missing_value_ignored'] == 0 for x in losses))
        self.assertEqual(state, original)
        self.assertEqual(op, frozen)
        with self.assertRaises(ExecutionError):
            execute_mixed_groupby(state, op)

    def test_real_absence_still_requires_explicit_policy(self):
        with self.assertRaisesRegex(ExecutionError, 'explicit missing_value'):
            parse_policy_component('8–3', spec(2))
        value, audit = parse_policy_component('8–3', spec(2, True))
        self.assertEqual(value, 0)
        self.assertFalse(audit['copy_verified'])
        self.assertIsNone(audit['start'])
        self.assertNotIn('redundant_missing_value_ignored', audit)

    def test_redundant_policy_never_converts_dirty_or_missing_cells(self):
        for invalid in [None, '', 'N/A', '8–', '8––1', '8–3–', '8–3 (.333)', '-8–3', '8-3']:
            with self.subTest(invalid=invalid), self.assertRaises(ExecutionError):
                parse_policy_component(invalid, spec(1, True))

    def test_invalid_zero_types_and_unknown_keys_fail_even_on_empty_domain(self):
        state = TableState.from_table({'headers': ['Record'], 'rows': []})
        for invalid in [False, True, 1, None, '0', 0.0]:
            op = operation()
            op['aggregations'][1]['component']['missing_value'] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ExecutionError):
                execute_policy_groupby(state, op)
        op = operation()
        op['aggregations'][1]['component']['unknown'] = 'ignored?'
        with self.assertRaises(ExecutionError):
            execute_policy_groupby(state, op)

    def test_valid_rows_followed_by_invalid_row_roll_back(self):
        state = TableState.from_table({'headers': ['Record'], 'rows': [['8–3'], ['11–4–1'], ['N/A']]})
        original = deepcopy(state)
        with self.assertRaises(ExecutionError):
            execute_policy_groupby(state, operation())
        self.assertEqual(state, original)

    def test_explicit_chain_version_is_required(self):
        state = TableState.from_table({'headers': ['Record'], 'rows': [['8–3'], ['11–4–1']]})
        op = operation()
        op['aggregations'][1]['component']['missing_value'] = 0
        plan = [op, {'op': 'Generate_key_rows_abstract'}]
        result, trace = run_component_chain(state, plan, component_schema='mixed-v2')
        self.assertEqual(result.rows, [{'wins': 19, 'losses': 7, 'ties': 1}])
        self.assertTrue(result.abstracts_ready)
        self.assertEqual(trace[0]['component_audit']['redundant_missing_value_outputs'], ['losses'])
        with self.assertRaises(ExecutionError):
            run_component_chain(state, plan, component_schema='mixed-v1')


if __name__ == '__main__':
    unittest.main()
