import unittest
from copy import deepcopy

from tableqa.comparison_branches import comparison_view


def equal(value):
    return dict(op="filter", column="c0", cmp="eq", value=value, type="text")


class ComparisonBranchTests(unittest.TestCase):
    def setUp(self):
        self.table = dict(headers=["club", "pts"], rows=[["east", "12"], ["north", "2"], ["west", "8"]])
        self.pair = [equal("west"), equal("east"), {"op": "abstract"}]
        self.q = "east has more points than west"
        self.group = dict(op="group_aggregate", by=["c0"], aggregations=[dict(fn="count", **{"as":"total"})])

    def test_order_kept_and_counterfactual_changes_evidence(self):
        ops = deepcopy(self.pair)
        ops.insert(1, dict(op="select", mode="first", n=1))
        original = deepcopy(ops)
        result = comparison_view(self.q, self.table, ops)
        self.assertEqual(ops, original)
        self.assertTrue(result["original_empty"])
        self.assertEqual([r["row_id"] for r in result["rows"]], ["r0", "r2"])
        self.assertEqual(result["branches"][0]["key_cells"], ["r2:c0"])
        self.assertEqual(result["omitted"], [ops[1]])
        self.table["rows"][2][1] = "99"
        other = comparison_view(self.q, self.table, ops)
        self.assertNotEqual(other["rows"], result["rows"])
        self.assertEqual(result["branches"], other["branches"])
        self.assertNotIn("answer", other)

    def test_group_counts_and_shared_year(self):
        t = dict(headers=["date"], rows=[["2 march 2010"], ["3 march 2010"], ["3 march 2010"]])
        p = [self.group, equal("3 march 2010"), equal("2 march 2010"), self.pair[-1]]
        q = "in 2010, 1 game on march 2 and 2 games on march 3"
        output = comparison_view(q, t, p)
        self.assertEqual(output["branches"][0]["key_cells"], ["r1:c0", "r2:c0"])
        self.assertEqual([r["fields"][1]["value"] for r in output["rows"]], [1, 2])
        for question in [q.replace("2010", "2011"), q + " in 2011"]:
            self.assertIsNone(comparison_view(question, t, p))

    def test_no_lost_membership(self):
        self.table["rows"].append(["west", "4"])
        cut = dict(op="select", mode="first", n=1)
        for ops in ([self.pair[0], cut, *self.pair[1:]],
                    [*self.pair[:2], cut, self.pair[-1]]):
            query = self.q
            if ops[1] == self.pair[1]:
                ops = [ops[1], ops[0], *ops[2:]]
            self.assertIsNone(comparison_view(query, self.table, ops))
        self.assertEqual(len(comparison_view(self.q, self.table, self.pair)["rows"]), 3)

    def test_unanchored_same_row_and_unmatched_values_abstain(self):
        for q in ["west and east are in the same game", "west and east",
                  "east is better than west and east", "eastern has more than western",
                  "east has more points than west in the same row"]:
            self.assertIsNone(comparison_view(q, self.table, self.pair))
        self.table["rows"].pop()
        self.assertIsNone(comparison_view(self.q, self.table, self.pair))

    def test_unsupported_operations_abstain(self):
        for ops in [[], self.pair[:-1], [equal("north"), *self.pair],
                    [dict(self.pair[0], column="c1"), *self.pair[1:]],
                    [dict(self.pair[0], cmp="contains"), *self.pair[1:]],
                    [dict(op="project", columns=["c1"]), *self.pair]]:
            self.assertIsNone(comparison_view(self.q, self.table, ops))
