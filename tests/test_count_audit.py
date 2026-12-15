"""表头/空表/重复行/筛选分组计数，以及真正+1回归的检测。"""
from copy import deepcopy
import unittest

from tableqa.core import TableState, run_plan
from tableqa.count_audit import audit_counts


class CountAuditTests(unittest.TestCase):
    def count(self, rows, by=None, prefix=None):
        return run_plan(TableState.from_table({'headers':['Group','Value'],'rows':rows}),
            (prefix or [])+[{'op':'group_aggregate','by':by or [],
                            'aggregations':[{'fn':'count','as':'n'}]}])

    def test_header_is_not_counted_but_matching_data_and_duplicate_rows_are(self):
        state,trace = self.count([['Group','Value'],['A',0],['A',0]])
        self.assertEqual(state.rows,[{'n':3}])
        self.assertTrue(audit_counts(trace)[0]['matches_actual_data_rows'])

    def test_empty_global_is_zero_and_empty_grouped_has_no_groups(self):
        for by,expected in [(None,[0]),(['c0'],[])]:
            _,trace = self.count([],by)
            self.assertEqual(audit_counts(trace)[0]['expected_counts'],expected)
            self.assertTrue(audit_counts(trace)[0]['matches_actual_data_rows'])

    def test_filtered_groups_and_artificial_plus_one_are_detected(self):
        _,trace = self.count([['A',1],['A',2],['B',3]],['c0'],
            [{'op':'filter','column':'c1','cmp':'ge','value':2,'type':'number'}])
        check = audit_counts(trace)[0]
        self.assertEqual(check['expected_counts'],[1,1])
        corrupted = deepcopy(trace);corrupted[-1]['after']['rows'][0]['n']+=1
        self.assertFalse(audit_counts(corrupted)[0]['matches_actual_data_rows'])


if __name__ == '__main__':
    unittest.main()
