import unittest
from tableqa.core import TableState, ExecutionError
from tableqa.duration_order import execute_duration, seconds
from tableqa.numeric_views import execute_numeric_view


class DurationTest(unittest.TestCase):
    spec = {"kind": "minutes_seconds"}
    sort = dict(op="Groupby_or_sortby_column", mode="sortby", column="c0",
                type="number", descending=True, numeric_view=spec)

    def state(self, values):
        return TableState.from_table(dict(headers=["Length"], rows=[[v] for v in values]))

    def test_order_and_ties(self):
        state = self.state(["9:59", "10:00", " 10:00 "])
        ordered, audit = execute_duration(state, self.sort)
        self.assertEqual(ordered.row_ids, ["r1","r2","r0"])
        self.assertEqual(audit["extractions"][1]["numeric_value"], "600")
        self.assertEqual(audit["extractions"][1]["source_cells"], ["r1:c0"])
        extreme = dict(op="Select_key_rows", mode="extreme", column="c0", which="max", numeric_view=self.spec)
        result, _ = execute_duration(ordered, extreme)
        self.assertEqual(result.row_ids, ["r1","r2"])
        self.assertEqual(result.rows[1]["c0"], " 10:00 ")

    def test_reject_malformed(self):
        for cell in ["1:60", "1:2", "1:02:03", "1:00 (live)", None, "1.5:00", "-1:00"]:
            with self.assertRaises(ExecutionError):
                seconds(cell, self.spec)

    def test_rollback_and_protocol(self):
        state = self.state(["1:23", "unknown"])
        before = state.view()
        with self.assertRaises(ExecutionError):
            execute_duration(state, self.sort)
        self.assertEqual(before, state.view())
        with self.assertRaises(ExecutionError):
            execute_numeric_view(self.state(["1:23"]), self.sort)

    def test_question_scope_and_output(self):
        from tableqa.duration_order import track_scope
        h = ["Title", "Time"]
        self.assertEqual(track_scope("What is the longest track in terms of time?", h)["field"], "title")
        self.assertEqual(track_scope("What was the length of the shortest track?", h)["field"], "duration")
        for q in ("Which song has the longest weeks on the chart?", "What is the longest song in 2001?",
                  "Who performed the longest song?", "What was the shortest race?"):
            self.assertIsNone(track_scope(q,h))
        self.assertIsNone(track_scope("What is the longest song?", h + ["Length"]))
