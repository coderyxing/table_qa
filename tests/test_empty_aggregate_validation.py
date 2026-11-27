"""空行域不能让非法算子通过；合法空分组、零计数和回滚保持原语义。"""
from copy import deepcopy
import unittest

from tableqa.core import TableState, ExecutionError, execute, run_plan, reads, writes
from tableqa.operation_language import decode_operations, FOUR_TYPES


class EmptyAggregateValidationTests(unittest.TestCase):
    def state(self, populated=False):
        return TableState.from_table({'headers': ['Group', 'Value'], 'rows': [['A', '2'], ['B', '3']] if populated else []})

    def test_unknown_function_and_missing_numeric_column_reject_independent_of_row_count(self):
        for populated in [False, True]:
            for agg in [{'fn': 'median', 'column': 'c1', 'as': 'n'}, {'fn': 'sum', 'as': 'n'}]:
                s = self.state(populated); before = s.signature()
                with self.subTest(populated=populated, agg=agg), self.assertRaises(ExecutionError):
                    execute(s, {'op': 'group_aggregate', 'by': ['c0'], 'aggregations': [agg]})
                self.assertEqual(s.signature(), before)

    def test_malformed_aggregate_containers_are_execution_errors_not_attribute_errors(self):
        for aggs in [None, 'count', ['count'], [None], [{}]]:
            op = {'op': 'group_aggregate', 'by': [], 'aggregations': aggs}
            for function in [reads, writes, lambda op: execute(self.state(), op)]:
                with self.subTest(aggs=aggs), self.assertRaises(ExecutionError):
                    function(op)

    def test_output_name_collisions_reject_even_without_groups(self):
        for by, aggs in [(['c0', 'c0'], [{'fn': 'count', 'as': 'n'}]),
                         (['c0'], [{'fn': 'count', 'as': 'c0'}]),
                         ([], [{'fn': 'count', 'as': 'n'}, {'fn': 'count', 'as': 'n'}])]:
            with self.assertRaises(ExecutionError):
                execute(self.state(), {'op': 'group_aggregate', 'by': by, 'aggregations': aggs})

    def test_valid_empty_grouped_numeric_aggregates_still_return_no_groups(self):
        for fn in ['sum', 'mean', 'min', 'max']:
            result = execute(self.state(), {'op': 'group_aggregate', 'by': ['c0'],
                                           'aggregations': [{'fn': fn, 'column': 'c1', 'as': 'n'}]})
            self.assertEqual(result.rows, [])
            self.assertEqual(result.columns, ['c0', 'n'])

    def test_count_zero_and_legacy_empty_count_column_preserve_semantics(self):
        for extra in [{}, {'column': None}, {'column': ''}]:
            result = execute(self.state(), {'op': 'group_aggregate', 'by': [],
                                           'aggregations': [{'fn': 'count', 'as': 'n', **extra}]})
            self.assertEqual(result.rows, [{'n': 0}])
        with self.assertRaisesRegex(ExecutionError, 'Empty numeric'):
            execute(self.state(), {'op': 'group_aggregate', 'by': [],
                                   'aggregations': [{'fn': 'sum', 'column': 'c1', 'as': 'n'}]})

    def test_four_type_empty_group_then_global_group_count_is_legal(self):
        public = [{'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c1', 'cmp': 'gt', 'value': 10, 'type': 'number'},
                  {'op': 'Groupby_or_sortby_column', 'mode': 'groupby', 'by': ['c0'], 'aggregations': [{'fn': 'count', 'as': 'n'}]},
                  {'op': 'Groupby_or_sortby_column', 'mode': 'groupby', 'by': [], 'aggregations': [{'fn': 'count', 'as': 'groups'}]},
                  {'op': 'Generate_key_rows_abstract'}]
        result, _ = run_plan(self.state(True), decode_operations(public, FOUR_TYPES))
        self.assertEqual(result.rows, [{'groups': 0}])
        self.assertTrue(result.abstracts_ready)

    def test_invalid_extreme_direction_rejects_on_empty_rows(self):
        for populated in [False, True]:
            with self.assertRaisesRegex(ExecutionError, 'Invalid extreme'):
                execute(self.state(populated), {'op': 'select', 'mode': 'extreme', 'column': 'c1', 'which': 'middle'})
        for which in ['min', 'max']:
            result = execute(self.state(), {'op': 'select', 'mode': 'extreme', 'column': 'c1', 'which': which})
            self.assertEqual(result.rows, [])

    def test_invalid_later_aggregation_reports_true_step_even_in_projection_lookahead(self):
        bad = {'op': 'group_aggregate', 'by': ['c0'], 'aggregations': [{'fn': 'median', 'column': 'c1', 'as': 'n'}]}
        plan = [{'op': 'project', 'columns': ['c0', 'c1']}, {'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'absent'}, bad]
        s = self.state(True); before = s.signature()
        with self.assertRaises(ExecutionError) as caught:
            run_plan(s, plan)
        self.assertEqual(caught.exception.operation_index, 2)
        self.assertEqual(s.signature(), before)


if __name__ == '__main__':
    unittest.main()
