import unittest
from tableqa.calendar_order import execute_date, ordinal, SPEC
from tableqa.core import TableState, ExecutionError


class CalendarOrder(unittest.TestCase):
    def state(self, *values):
        return TableState.from_table(dict(headers=["Date"],rows=[[v] for v in values]))

    def test_strict_threshold(self):
        state = self.state("april 3 , 1981","April 10, 1981","11 April 1981")
        for cmp, expected in [("gt", ["r2"]), ("ge", ["r1","r2"]), ("lt", ["r0"]), ("le", ["r0","r1"])]:
            result, audit = execute_date(state,dict(op="filter",type="text",cmp=cmp,column="c0",value="10 april 1981"))
            self.assertEqual(result.row_ids,expected)
            self.assertEqual(audit["extractions"][0]["iso"], "1981-04-03")
            self.assertEqual(audit["extractions"][0]["source_cells"], ["r0:c0"])

    def test_mixed_order_and_ties(self):
        state = self.state("December 4, 1960","September 18, 1960","18 september 1960","29 February 1960")
        result,_ = execute_date(state,dict(op="sort",type="text",column="c0",descending=False))
        self.assertEqual(result.row_ids, ["r3","r1","r2","r0"])
        self.assertEqual(result.rows[2]["c0"], "18 september 1960")

    def test_refuse_incomplete_or_invalid(self):
        for raw in ["29 February 1900","31 april 2010","02/03/2020","July 1","1 May 1998 note"]:
            with self.assertRaises(ExecutionError):
                ordinal(raw,SPEC)
        state = self.state("1 May 1998","unknown")
        before = state.view()
        with self.assertRaises(ExecutionError):
            execute_date(state,dict(op="sort",type="text",column="c0",descending=True))
        self.assertEqual(state.view(),before)
