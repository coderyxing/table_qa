import unittest
from copy import deepcopy

from tableqa.explicit_counts import omitted_count, requests


def delivered(t):
    return dict(columns=[dict(column=f"c{j}", header=h) for j, h in enumerate(t["headers"])],
                rows=[dict(row_id=f"r{i}", values=r.copy()) for i, r in enumerate(t["rows"])])


class ExplicitCountTest(unittest.TestCase):
    def setUp(self):
        self.t = dict(headers=["Category", "Total", "North", "South"],
                      rows=[["Total No. of schools", "1,230", "-", "-"],
                            ["Enrolment", "60,000", "20,000", "40,000"]])
        self.q = "What is Briar's enrolment and how many schools are there?"
        self.a = "Briar enrolled 60,000 pupils."
        self.title = "Briar, East"

    def suggestion(self):
        return omitted_count(self.q, self.title, self.t, delivered(self.t), self.a)

    def test_source_link_and_counterfactual(self):
        before = deepcopy(self.t)
        result = self.suggestion()
        self.assertEqual(result["witness"]["cell"], "r0:c1")
        self.assertEqual(result["answer"], self.a + " The table lists 1,230 schools.")
        self.assertEqual(before, self.t)
        self.t["rows"][0][1] = "1231"
        self.assertEqual(self.suggestion()["addition"], "The table lists 1231 schools.")
        self.t["rows"] = [r[::-1] for r in self.t["rows"][::-1]]
        self.t["headers"].reverse()
        self.assertEqual(self.suggestion()["witness"]["cell"], "r1:c2")

    def test_missing_or_forged_delivery_cannot_supply_a_fact(self):
        for delete in ("row", "field", "duplicate", "rename", "id", "substitute"):
            ev = delivered(self.t)
            if delete == "row":
                ev["rows"].pop(0)
            elif delete == "field":
                ev["rows"][0]["values"].pop(1)
            elif delete == "duplicate":
                ev["rows"].append(ev["rows"][0])
            elif delete == "rename":
                ev["columns"][1]["header"] = "Average"
            elif delete == "id":
                ev["rows"][0]["row_id"] = "r-1"
            else:
                ev["rows"][0]["values"][1] = "340"
            self.assertIsNone(omitted_count(self.q, self.title, self.t, ev, self.a))

    def test_do_not_overwrite_claims_or_duplicate_counts(self):
        for a in ("Briar has 33 schools.", "Briar has one school.", "Briar 1230.", "Unaffiliated.", ""):
            self.a = a
            self.assertIsNone(self.suggestion())

    def test_ambiguous_units_counts_and_repeated_labels(self):
        for v in ("4.3", "4 thousand", "0.4%", "12,34", "-43", "-", 500, "1"):
            self.t["rows"][0][1] = v
            self.assertIsNone(self.suggestion())
        self.t["rows"][0][1] = "0"
        self.assertIsNotNone(self.suggestion())
        self.t["rows"].append(["Number of schools", "5", "", ""])
        self.assertIsNone(self.suggestion())

    def test_explicit_noun_and_unique_subject_required(self):
        for q in ("How many schools are in nearby towns?", "Does Briar have schools?",
                  "How many more schools are in Briar?", "How many schools per district in Briar?"):
            self.assertFalse(requests(q, self.title, self.t))
        self.t["headers"][2] = "Count"
        self.assertIsNone(self.suggestion())

    def test_secondary_numbers_and_implicit_count_abstain(self):
        self.t["rows"][0][3] = 0
        self.assertIsNone(self.suggestion())
        self.t["rows"][0][3] = ""
        self.t["rows"][0][0] = "Schools"
        self.assertIsNone(self.suggestion())
