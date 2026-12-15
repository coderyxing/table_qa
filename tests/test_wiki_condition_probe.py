import unittest
from scripts.audit_wikitq_conditions import stress
from tableqa.wiki_condition_probe import probe
from tableqa.count_binding import derive_count
from tableqa.operation_language import decode_operations, FOUR_TYPES_RELATIVE


class WikiProbeTests(unittest.TestCase):
    def setUp(self):
        self.table = dict(headers=["City", "Country", "Seats"],
                          rows=[["Madison", "USA", "6"], ["Toronto", "Canada", "10"],
                                ["Austin", "USA", "4"]])

    def check(self, text, value, kind, table=None):
        result = probe(text, table or self.table)
        self.assertIsNotNone(result)
        self.assertEqual((result["value"], result["kind"]), (value, kind))
        return result

    def test_count_units_and_user_threshold(self):
        self.check("What is the number of cities?", "3", "count")
        a = self.check("How many different countries are there?", "2", "count")
        self.assertEqual(a["witness"]["members"]["g0"], ["r0", "r2"])
        self.check("How many cities are in USA?", "2", "count")
        self.check("How many cities with country of Canada?", "1", "count")
        self.check("How many cities have at least 6 seats?", "2", "count")
        self.check("How many cities have more than 6 seats?", "1", "count")
        self.assertIsNone(derive_count("How many countries?", self.table))

    def test_count_abstentions(self):
        for text in ["How many seats?", "How many cities had at least 6.1 seats?",
                     "How many cities have more than 6 seats and are in USA?",
                     "How many cities are not in Canada?", "How many cities are in USA or Canada?",
                     "How many cities were shown in Canada in June?", "How many cities before Madison?",
                     "How many cities have more than 30 seats?"]:
            self.assertIsNone(probe(text, self.table), text)
        self.table["headers"][1] = "Sponsor"
        self.assertIsNone(probe("How many cities are in Canada?", self.table))
        self.table["headers"][1] = "Country"
        self.table["rows"][1][1] = "USA East"
        self.assertIsNone(probe("How many cities are in USA?", self.table))

    def test_exact_lookup_requires_unique_anchor(self):
        a = self.check("What is the country of Toronto?", "Canada", "lookup")
        self.assertEqual(a["witness"]["selected"], ["r1"])
        self.check("What city has the country of Canada?", "Toronto", "lookup")
        self.assertIsNone(probe("What is the city of USA?", self.table))
        self.assertIsNone(probe("What is the country of Toront?", self.table))
        self.assertIsNone(probe("What is the country of Austin and Toronto?", self.table))
        self.table["headers"][2] = "Country"
        self.assertIsNone(probe("What is the country of Austin?", self.table))

    def test_neighbor_uses_current_order_and_rejects_invalid_anchor(self):
        a = self.check('Which city is listed right after "Toronto"?', "Austin", "neighbor")
        self.assertEqual(a["protocol"], FOUR_TYPES_RELATIVE)
        self.assertEqual(a["witness"]["anchors"], ["r1"])
        self.assertEqual(decode_operations(a["operations"], a["protocol"])[0]["offset"], 1)
        self.check("What was the previous city before Toronto?", "Madison", "neighbor")
        self.check("What city is above Toronto?", "Madison", "neighbor")
        for text in ("What is the next city before Toronto?", "What is the city after Toronto?",
                     "What is the next city after Austin?", "Which city is listed before Madison?",
                     "What city is below Canada?", "What country is below USA?"):
            self.assertIsNone(probe(text, self.table), text)

    def test_extreme_compares_entire_numeric_column(self):
        self.check("Which city has the most seats?", "Toronto", "extreme")
        self.check("Which city has the fewest seats?", "Austin", "extreme")
        self.check("What is the highest seats?", "10", "extreme")
        for bad in ("10", "12%", "N/A", "11 or 12"):
            self.table["rows"][2][2] = bad
            self.assertIsNone(probe("Which city has the most seats?", self.table))
        self.table["headers"][2] = "Rank"
        self.assertIsNone(probe("Which city has the highest rank?", self.table))

    def test_summary_or_empty_domain(self):
        self.table["rows"].append(["Total", "All", "20"])
        for text in ("Which city has the most seats?", "How many cities are listed?",
                     "Which city is listed after Austin?"):
            self.assertIsNone(probe(text, self.table))
        self.table["rows"] = []
        self.assertIsNone(probe("Which city has the most seats?", self.table))

    def test_sensitivity_to_member_addition_and_changed_cells(self):
        for q in ("What city is listed before Toronto?", "Which city has the most seats?",
                  "What is the country of Austin?", "How many cities are in USA?",
                  "How many cities have at least 6 seats?", "How many different countries are there?"):
            hypothesis = probe(q, self.table)
            checks = stress(q, self.table, hypothesis)
            self.assertGreaterEqual(len(checks), 3)
            self.assertTrue(all(checks.values()), (q, checks))
