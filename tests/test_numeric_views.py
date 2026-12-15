"""显式格式的排序反例、来源、并列和失败回滚；不使用基准参考答案。"""
from decimal import Decimal
import unittest

from tableqa.core import ExecutionError, TableState, number
from tableqa.numeric_views import execute_numeric_view, parse_numeric_view
from tableqa.operation_language import FOUR_TYPES, lower_operation


class NumericViewTests(unittest.TestCase):
    def state(self, values):
        return TableState.from_table({'headers':['Name','Area'],
                                     'rows':[[f'Entity{i}',v] for i,v in enumerate(values)]})

    def operation(self, **updates):
        value = {'op':'Groupby_or_sortby_column', 'mode':'sortby', 'column':'c1',
                 'type':'number', 'descending':True,
                 'numeric_view':{'kind':'unit_suffix','unit':'km2'}}
        value.update(updates)
        return value

    def test_complete_unit_and_character_span(self):
        raw = '  1,200.5 km²  '
        value, span = parse_numeric_view(raw, {'kind':'unit_suffix','unit':'km²'})
        self.assertEqual(value, Decimal('1200.5'))
        self.assertEqual(raw[span['start']:span['end']], '1,200.5')
        for cell in ['9–10 km2','1 m (3 ft)','2020-2021 km2','5% km2',
                     '1 km2 note','1 km','1','N/A','1,2 km2','1e101 km2']:
            with self.subTest(cell=cell), self.assertRaises(ExecutionError):
                parse_numeric_view(cell, {'kind':'unit_suffix','unit':'km2'})

    def test_sort_uses_numeric_order_keeps_ties_original_values_and_lineage(self):
        original = self.state(['9 km2','80 km2','80 km2'])
        before = original.signature()
        result, audit = execute_numeric_view(original, self.operation())
        self.assertEqual(result.row_ids, ['r1','r2','r0'])
        self.assertEqual([r['c1'] for r in result.rows], ['80 km2','80 km2','9 km2'])
        self.assertEqual(result.columns, original.columns)
        self.assertEqual(result.lineage, original.lineage)
        self.assertEqual(result.evidence, {'r0:c1','r1:c1','r2:c1'})
        self.assertEqual(audit['extractions'][1]['source_cells'], ['r1:c1'])
        self.assertEqual(original.signature(), before)

    def test_extreme_and_numeric_threshold_preserve_all_ties(self):
        state = self.state(['9 km2','80 km2','80 km2'])
        op = {'op':'Select_key_rows','mode':'extreme','column':'c1','which':'max',
              'numeric_view':{'kind':'unit_suffix','unit':'km2'}}
        result, _ = execute_numeric_view(state, op)
        self.assertEqual(result.row_ids, ['r1','r2'])
        op = dict(op, mode='filter', cmp='gt', value=10, type='number')
        del op['which']
        result, _ = execute_numeric_view(state, op)
        self.assertEqual(result.row_ids, ['r1','r2'])

    def test_hash_rank_is_explicit_and_is_number_reports_rejected_cells(self):
        state = self.state(['#2','#11','', '#11 (poll)', 'N/A'])
        op = {'op':'Select_key_rows','mode':'filter','column':'c1','cmp':'is_number',
              'type':'number','numeric_view':{'kind':'hash_rank'}}
        result, audit = execute_numeric_view(state, op)
        self.assertEqual(result.row_ids, ['r0','r1'])
        self.assertEqual([x['parsed'] for x in audit['extractions']], [True,True,False,False,False])
        for cell in ['#0','#-1','#1.5','#1 Team','12th','#1000000000']:
            with self.subTest(cell=cell), self.assertRaises(ExecutionError):
                parse_numeric_view(cell, {'kind':'hash_rank'})

    def test_malformed_cell_rolls_back_and_empty_table_still_validates(self):
        state = self.state(['9 km2','80 m2']); before = state.signature()
        with self.assertRaises(ExecutionError):execute_numeric_view(state, self.operation())
        self.assertEqual(before, state.signature())
        for op in [self.operation(numeric_view={'kind':'unit_suffix','unit':'.*'}),
                   self.operation(descending='yes'), self.operation(column='absent'),
                   self.operation(type='text')]:
            with self.subTest(op=op), self.assertRaises(ExecutionError):
                execute_numeric_view(self.state([]), op)
        result, audit = execute_numeric_view(self.state([]), self.operation())
        self.assertEqual(result.rows, [])
        self.assertEqual(audit['extractions'], [])

    def test_default_rejects_extension_and_no_missing_row_is_reintroduced(self):
        with self.assertRaises(ExecutionError):lower_operation(self.operation(), FOUR_TYPES)
        with self.assertRaises(ExecutionError):number('9 km2')
        state = self.state(['9 km2','80 km2'])
        from tableqa.core import execute
        subset = execute(state, {'op':'select','mode':'first','n':1})
        result, _ = execute_numeric_view(subset, self.operation())
        self.assertEqual(result.row_ids, ['r0'])

    def test_pool_profile_does_not_equate_partial_cell_support_to_complete_column(self):
        from scripts.audit_numeric_views import table_profiles
        table = {'headers':['Rank','Area','Name'],
                 'rows':[['#3','8 km2','A'],['#4','90 km2','B'],['','N/A','C']]}
        result = table_profiles(table)
        self.assertEqual(len(result), 2)
        self.assertTrue(all(x['unmatched_cells']==1 for x in result))
        self.assertTrue(all(not x['one_format_covers_all_rows'] for x in result))
        for row in table['rows'][:2]:
            row[1] = '2 m2'
        self.assertFalse(table_profiles(table)[1]['one_format_covers_all_rows'])


if __name__ == '__main__':
    unittest.main()
