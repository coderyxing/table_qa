import unittest
from tableqa.mention_witnesses import mention_witnesses, comparison_steps


class MentionWitnesses(unittest.TestCase):
    def test_question_does_not_prove_visibility(self):
        table = dict(headers=["team"],rows=[["Alpha"],["Beta Club"]])
        payload = dict(question="Alpha or Beta Club", evidence=dict(rows=[dict(text="team = Alpha")]))
        a,b = mention_witnesses(payload["question"],table,payload)
        self.assertTrue(a["visible"])
        self.assertFalse(b["visible"])
        before = dict(columns=["c0"], row_ids=["r1"], rows=[dict(c0="Beta Club")])
        trace = [dict(operation=dict(op="sort"),before=before)]
        self.assertEqual(comparison_steps(b,trace),[1])
        before["rows"][0]["c0"] = "Alpha"
        self.assertEqual(comparison_steps(b,trace),[])

    def test_ignore_duplicate_and_synthetic(self):
        table = dict(headers=["name","path"],rows=[["Alpha","Omega"],["Alpha","Delta"]])
        self.assertEqual(mention_witnesses("Alpha or Omega",table,dict(evidence={}),1),[])

    def test_whole_phrase(self):
        table = dict(headers=["name"],rows=[["Paris"],["Paris Club"]])
        links = mention_witnesses("Paris Club",table,dict(evidence=dict(rows=["Paris Clubs"])))
        self.assertEqual(len(links),1)
        self.assertFalse(links[0]["visible"])
