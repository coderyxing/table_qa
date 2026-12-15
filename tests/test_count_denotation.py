import unittest

from tableqa.count_denotation import count_readout


def count(by):
    return {"op": "group_aggregate", "by": by, "aggregations": [{"fn": "count", "as": "n"}]}


def threshold(col, value, kind="number"):
    return dict(op="filter", column=col, cmp="ge", type=kind, value=value)


class CountDenotationTests(unittest.TestCase):
    def setUp(self):
        self.table = dict(headers=["City", "Distance"],
                          rows=[["A", "8"], ["A", "10"], ["B", "9"], ["C", "4"]])
        self.stop = {"op": "abstract"}

    def evaluate(self, q, *ops):
        return count_readout(q, self.table, [*ops, self.stop])

    def test_occurrences_and_unique_groups(self):
        group = count(["c0"])
        all_rows = self.evaluate("How many cities were listed?", group)
        unique = self.evaluate("What is the number of distinct cities in the table?", group)
        self.assertEqual(all_rows["value"], 4)
        self.assertEqual(unique["value"], 3)
        self.assertEqual(unique["members"]["g0"], ["r0", "r1"])
        self.assertIsNone(self.evaluate("How many cities?", group))

    def test_threshold_changes_selection_unit(self):
        ops = (count(["c0"]), threshold("n", 2))
        result = self.evaluate("How many cities had at least two observations?", *ops)
        self.assertEqual(result["kind"], "qualifying_groups")
        self.assertEqual(result["value"], 1)
        self.assertEqual(result["groups"], ["g0"])
        for question in ("How many cities had more than two observations?",
                         "How many cities had at least 2.5 observations?",
                         "How many cities had at least 3 observations?",
                         "How many teams had at least two observations?"):
            self.assertIsNone(self.evaluate(question, *ops))

    def test_numeric_filter_checked_on_all_rows(self):
        q = "What is the number of times the distance was 8 or more?"
        result = self.evaluate(q, threshold("c1", 8), count([]))
        self.assertEqual(result["value"], 3)
        self.assertEqual(result["inputs"], ["r0", "r1", "r2"])
        self.assertIsNone(self.evaluate(q, threshold("c1", "8", "text"), count([])))
        self.assertIsNone(self.evaluate(q.replace("8", "9.8"), threshold("c1", 8), count([])))

    def test_empty_or_hidden_condition_abstain(self):
        cities = count(["c0"])
        for q in ("How many cities were listed before 2012?", "How many more cities were listed?",
                  "Which city had the highest number of observations?",
                  "How many cities were listed and how many were new?"):
            self.assertIsNone(self.evaluate(q, cities))
        self.assertIsNone(self.evaluate("How many times was distance 20 or more?",
                                        threshold("c1", 20), count([])))
        self.table["rows"].append(["Total", "31"])
        self.assertIsNone(self.evaluate("How many cities were listed?", cities))

    def test_wrong_literal_missing_group_and_partial_selection(self):
        f = dict(op="filter", cmp="eq", column="c0", value="A", type="text")
        self.assertIsNone(self.evaluate("How many entries were for B?", f, count([])))
        self.assertIsNone(self.evaluate("How many entries were for A?", f))
        self.assertEqual(self.evaluate("How many entries were for A?", f, count([]))["value"], 2)
        self.assertIsNone(self.evaluate("How many entries were for A?", f, count([]),
                                        dict(op="select", mode="first", n=1)))
