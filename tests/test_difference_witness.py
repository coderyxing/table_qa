import unittest
from copy import deepcopy
from decimal import localcontext

from tableqa.difference_witness import claim, difference_witness


def empty_plan(first="Auburn", second="Dover", projection=("c0", "c2")):
    return [dict(op="project", columns=list(projection)),
            dict(op="filter", column="c0", type="text", cmp="eq", value=first),
            dict(op="select", mode="first", n=1),
            dict(op="filter", column="c0", type="text", cmp="eq", value=second),
            dict(op="abstract")]


class DifferenceWitnessTest(unittest.TestCase):
    def setUp(self):
        self.t = dict(headers=["club", "Points for", "POINTS against", "points"],
                      rows=[["Dover", "8", "977", "3"], ["Auburn", "4", "1,002", "3"]])
        self.q = "Auburn has 25 more points against them than Dover"
        self.clock = dict(headers=["team", "other", "best"],
                          rows=[["Dover", "1:02.301", "0:59.976"], ["Auburn", "1:01.199", "1:00.011"]])
        self.delta = "the difference in time of the best time for Auburn and Dover be 0.035"

    def test_statement_order_independent_of_plan_and_rows(self):
        for first, second in (("Dover", "Auburn"), ("Auburn", "Dover")):
            plan = empty_plan(first, second)
            before = deepcopy(plan)
            receipt = difference_witness(self.q, self.t, plan)
            self.assertEqual(plan, before)
            self.assertEqual(receipt["observed"], "25")
            self.assertEqual(receipt["answer"], 1)
            self.assertTrue(receipt["teacher_bound"])
            self.assertEqual([r["cell"] for r in receipt["operands"]], ["r1:c2", "r0:c2"])
            self.assertEqual(receipt["operations"][1]["cmp"], "in")

    def test_direction_and_target_are_independent(self):
        for q, answer in ((self.q, 1), (self.q.replace("25", "24"), 0),
                          (self.q.replace("more", "fewer"), 0),
                          ("Dover have 25 less point against than Auburn", 1),
                          ("Dover has 25 more points against than Auburn", 0)):
            self.assertEqual(difference_witness(q, self.t)["answer"], answer)
        self.t["rows"][1][2] = "1,003"
        self.assertEqual(difference_witness(self.q, self.t, empty_plan())["answer"], 0)

    def test_clock_carry_and_precision(self):
        with localcontext() as context:
            context.prec = 2
            h = difference_witness(self.delta, self.clock, empty_plan())
            self.assertEqual(h["observed"], "0.035")
            self.assertEqual(h["answer"], 1)
        for target in ("0.034", "0.04", "0.036"):
            self.assertEqual(difference_witness(self.delta.replace("0.035", target), self.clock)["answer"], 0)

    def test_clock_refuses_invalid_time_or_wrong_unit(self):
        for value in ("1:60.111", "0:00", "1:00.011 OT", "0:0.235", "2:03:01.1", None):
            t = deepcopy(self.clock)
            t["rows"][0][2] = value
            self.assertIsNone(difference_witness(self.delta, t))
        for value in ("35", "35 ms", "0.035 minutes", "3.5e-2", "-0.035"):
            self.assertIsNone(difference_witness(self.delta.replace("0.035", value), self.clock))

    def test_no_ambiguous_or_projected_away_measure(self):
        self.assertIsNone(difference_witness(self.q, self.t, empty_plan(projection=("c0", "c1"))))
        self.assertIsNone(difference_witness("Auburn has 25 more points than Dover", self.t))
        self.t["headers"][1] = "point against"
        self.assertIsNone(difference_witness(self.q, self.t, empty_plan()))

    def test_no_implicit_entity_or_hidden_reference(self):
        for q in (self.q + " during 2018", self.q.replace("Auburn", "Dover"),
                  self.q.replace("more", "not more"), self.q.replace("25", "at least 25"),
                  self.q.replace("25", "0"), self.q.replace("25", "25%"),
                  self.q.replace("25", "2,5"), "Not " + self.q):
            self.assertIsNone(difference_witness(q, self.t))
        self.t["rows"].append(self.t["rows"][0].copy())
        self.assertIsNone(difference_witness(self.q, self.t))

    def test_reject_counting_or_unrelated_operation(self):
        self.assertIsNone(difference_witness(self.q, self.t, []))
        other = empty_plan(second="Easton")
        self.assertIsNone(difference_witness(self.q, self.t, other))
        group = dict(op="group_aggregate", by=["c0"], aggregations=[{"fn": "count", "as": "n"}])
        self.assertIsNone(difference_witness(self.q, self.t, [group, *empty_plan()[1:]]))

    def test_unit_and_precision(self):
        t = dict(headers=["town", "points"], rows=[["Dover", "32.13"], ["Auburn", "33.21"]])
        q = "Auburn scored 1.08 more points than Dover."
        self.assertEqual(difference_witness(q, t)["answer"], 1)
        t["headers"][1] = "votes"
        self.assertIsNone(difference_witness(q, t))
        self.assertIsNone(claim("Auburn has 1.08 more votes than Dover"))
        self.assertIsNone(claim("Auburn scored 1 more vote than Dover"))

    def test_absolute_count_and_table_permutations(self):
        q = "The difference in goals between blue and amber is 3"
        for headers, rows in [(["team", "goals"], [["Blue", "12"], ["Amber", "15"]]),
                              (["goals", "team"], [["15", "Amber"], ["12", "Blue"]])]:
            h = difference_witness(q, dict(headers=headers, rows=rows))
            self.assertEqual(h["answer"], 1)
            self.assertFalse(h["teacher_bound"])

    def test_cannot_drop_a_branch_or_substitute_other_key(self):
        conflict = deepcopy(self.t)
        conflict["rows"][0][1] = "Auburn"
        conflict["rows"][1][1] = "Dover"
        self.assertIsNone(difference_witness(self.q, conflict))
        self.assertIsNone(difference_witness(self.q, self.t, empty_plan(first="Auburn", second="Auburn")))
