import unittest

from tableqa.frequency_scope import frequency_evidence


class FrequencyScopeTest(unittest.TestCase):
    def evidence(self, values, query="Which team appears the most?"):
        return frequency_evidence(query, dict(headers=["Team"], rows=[[v] for v in values]))

    def test_all_ties_and_blanks(self):
        result = self.evidence(["", "a", "b", "b", "a", "", ""])
        self.assertEqual(result["winners"], ["a","b"])
        self.assertEqual(result["groups"], {"a":["r1","r4"],"b":["r2","r3"]})
        self.assertEqual(result["empty"], ["r0","r5","r6"])

    def test_counterfactual(self):
        self.assertEqual(self.evidence(["a","b","a"])["winners"], ["a"])
        self.assertEqual(self.evidence(["a","b","b"])["winners"], ["b"])

    def test_no_implicit_scope(self):
        for query in ("Which team appears the most in 2012?", "Which team has the most wins?",
                      "Which team represented the most counties?"):
            self.assertIsNone(self.evidence(["a","a"],query))

    def test_ambiguous(self):
        for values in (["a","A","A"], ["unknown","unknown"], ["x","y"], ["",""]):
            self.assertIsNone(self.evidence(values))
        self.assertIsNone(frequency_evidence("Which team is most common?",
                          dict(headers=["Team","TEAM"],rows=[["a","a"]]*2)))
