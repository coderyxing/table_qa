import unittest

from tableqa.core import ExecutionError, TableState
from tableqa.numeric_feedback import checked, feedback, surface
from tableqa.accuracy import repair_feedback


class NumericFeedbackTest(unittest.TestCase):
    def test_display_only(self):
        for text, label in [("323 ft (98 m)", "multiple_numbers"), ("2:03", "colon_notation"),
                            ("1997–2006", "dash_pair"), ("–", "blank_or_marker"),
                            ("20 kw", "annotated_number"), ("none listed", "non_numeric_text")]:
            self.assertEqual(surface(text), label)

    def test_execution(self):
        state = TableState.from_table({"headers":["Name","Score"],"rows":[["A","3-1"],["B","1-1"]]})
        with self.assertRaises(ExecutionError) as raised:
            checked(state, [dict(op="project", columns=["c1"]),
                            dict(op="sort", column="c1", type="number")], evidence=True)
        msg = feedback(raised.exception)
        self.assertEqual((msg["block_step"],msg["action"],msg["column"],msg["form"]),
                         (2,"sort","c1","dash_pair"))
        self.assertFalse(msg["committed"])
        self.assertEqual(state.columns, ["c0","c1"])

    def test_no_guess_multi_aggregate(self):
        state = TableState.from_table({"headers":["a","b"],"rows":[["3-1","4"]]})
        op = dict(op="group_aggregate", by=[], aggregations=[
            {"fn":"mean","column":"c0","as":"x"}, {"fn":"sum","column":"c1","as":"y"}])
        with self.assertRaisesRegex(ExecutionError,"Ambiguous numeric") as raised:
            checked(state,[op],evidence=True)
        self.assertEqual(feedback(raised.exception), repair_feedback(raised.exception))

class OperandFeedbackTest(unittest.TestCase):
    def check_filter(self, cell, value, cmp="lt"):
        from tableqa.numeric_feedback import operand_feedback
        state = TableState.from_table({"headers":["A","B"],"rows":[[cell,"5"]]})
        op = dict(op="filter", column="c0", type="number", cmp=cmp, value=value)
        with self.assertRaises(ExecutionError) as exc:
            checked(state,[op], evidence=True)
        return operand_feedback(exc.exception)

    def test_column_literal(self):
        self.assertEqual(self.check_filter("4","c1")["form"], "column_id_as_literal")

    def test_cell_is_not_argument(self):
        self.assertNotIn("invalid_operand", self.check_filter("c1","4"))

    def test_invalid_member_before_scan(self):
        self.assertEqual(self.check_filter("c1",["4","c1"],"in")["invalid_operand"],"filter_literal")
