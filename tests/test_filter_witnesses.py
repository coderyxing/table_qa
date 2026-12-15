import unittest
from tableqa.filter_witnesses import filter_witnesses


class TestWitnesses(unittest.TestCase):
    table = {"headers":["name","score"],"rows":[["A","1"],["B","2"],["A","3"]]}
    a = dict(op="filter", column="c0", cmp="eq", value="A", type="text")
    end = {"op":"abstract"}

    def test_disjoint(self):
        w = filter_witnesses(self.table,[self.a,dict(self.a,value="B"),self.end])
        self.assertTrue(w["empty_result"])
        self.assertEqual(w["first_empty_step"],2)
        self.assertEqual(w["previous_rows"],["r0","r2"])
        self.assertEqual([x["row_id"] for x in w["diagnostic_rows"]],["r0","r1","r2"])
        self.assertEqual(w["independent_matches"][1]["row_ids"],["r1"])

    def test_first_absent(self):
        w = filter_witnesses(self.table,[dict(self.a,value="C"),self.a,self.end])
        self.assertEqual(w["first_empty_step"],1)
        self.assertEqual(w["independent_matches"][0]["row_ids"],[])
        self.assertEqual(len(w["diagnostic_rows"]),2)

    def test_skip(self):
        for ops in ([self.a,self.end],[self.a,self.a,self.end],
                    [self.a,dict(op="project",columns=["c1"]),self.end]):
            self.assertIsNone(filter_witnesses(self.table,ops))

    def test_grounded_pair_keeps_duplicates_and_pending(self):
        from tableqa.filter_witnesses import comparison_candidate
        numeric = dict(op="filter",column="c1",cmp="eq",type="number",value="1")
        ops = [self.a,numeric,dict(self.a,value="B"),self.end]
        result = comparison_candidate("A has the same score as B, compared with B",self.table,ops)
        self.assertIsNone(result)
        pair = comparison_candidate("Difference in points between B and A",self.table,ops)
        self.assertEqual(pair["row_ids"],["r0","r1","r2"])
        self.assertEqual(pair["pending"],[numeric])
        self.assertTrue(pair["original_empty"])

    def test_conjunction_or_ambiguous(self):
        from tableqa.filter_witnesses import comparison_candidate
        ops = [self.a,dict(self.a,value="B"),self.end]
        for q in ("A and B played the same game", "A and B", "A is higher than BC",
                  "A ranks higher than B overall", "A while B is in the same row"):
            self.assertIsNone(comparison_candidate(q,self.table,ops))
        self.assertIsNone(comparison_candidate("A scored more than 2",self.table,
            [self.a,dict(self.a,column="c1",value="2"),self.end]))
