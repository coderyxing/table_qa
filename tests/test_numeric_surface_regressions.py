"""真实故障的数值显示形式：支持明确分组，拒绝会改变数值含义的盲目去符号。"""
from decimal import Decimal
import unittest

from tableqa.core import number,ExecutionError,TableState,run_plan


class NumericSurfaceRegressions(unittest.TestCase):
    def test_clear_grouping_sign_and_percent_preserve_value(self):
        cases={'733 226':'733226','79 037 121':'79037121','1\u202f234.50':'1234.50',
               '1\u00a0234':'1234','1\u2009234':'1234','−5':'-5','- 5':'-5',
               '1,200':'1200','1,00,000':'100000','12.5 %':'.125','1e3':'1000'}
        for raw,expected in cases.items():
            with self.subTest(raw=raw):self.assertEqual(number(raw),Decimal(expected))

    def test_ambiguous_units_scores_ranges_and_bad_grouping_remain_errors(self):
        for raw in ['1,2','12,34','1,,200','1 23','1 234 56','1\n234','1_000',
                    '102.385 mph','2004–05','3 - 1','12,108¹','NaN',True,None]:
            with self.subTest(raw=raw):
                with self.assertRaises(ExecutionError):number(raw)

    def test_real_sort_case_replays_without_discarding_original_values(self):
        state=TableState.from_table({'headers':['City','Population'],
             'rows':[['A','733 226'],['B','79 037 121']]})
        result,_=run_plan(state,[{'op':'select','mode':'extreme','column':'c1','which':'max'},
                                {'op':'answer','columns':['c0']}])
        self.assertEqual(result.answer,['B'])
        self.assertEqual(result.rows[0]['c1'],'79 037 121')
        self.assertEqual(state.rows[0]['c1'],'733 226')


if __name__=='__main__':unittest.main()
