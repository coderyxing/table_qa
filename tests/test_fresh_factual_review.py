import copy
import unittest

from scripts.review_fresh_fetaqa import packet, render, combine, SEEDS


class FreshReviewTests(unittest.TestCase):
    def setUp(self):
        self.samples = [dict(dataset="fetaqa", id=str(i), split="validation", table_id=f"hidden-id-{i}",
                             reference="never-show-reference", question=f"question-{i}",
                             table={"headers": ["Title"], "rows": [["</script><script>bad()"]]})
                        for i in range(3)]
        def prediction(i, text):
            return dict(dataset="fetaqa", id=str(i), status="ok" if text else "failed", answer=text)
        self.arms = dict(direct=[prediction(i, "A") for i in range(3)],
                         improved=[prediction(i, x) for i, x in enumerate(["A", "B", "C"])],
                         original=[prediction(i, x) for i, x in enumerate([None, "B", "C"])])
        self.answers = {}
        self.keys = {}
        for who in SEEDS:
            doc, self.keys[who] = packet(self.samples, self.arms, who)
            ratings = {a["id"]: dict(supported="yes", complete="yes", note="fixture")
                       for case in doc["items"] for a in case["answers"]}
            self.answers[who] = dict(name=f"fixture-{who}", ratings=ratings,
                                     **{k: doc[k] for k in ("schema", "binding", "reviewer")})

    def test_only_table_question_and_anonymous_text(self):
        doc, _ = packet(self.samples, self.arms, "A")
        html = render(doc)
        for private in ("never-show-reference", "hidden-id", "</script><script>bad()", "reference_private"):
            self.assertNotIn(private, html)
        self.assertIn(r"\u003c/script>", html)
        self.assertEqual(len(self.answers["A"]["ratings"]), 5)
        self.assertEqual(self.keys["A"]["0"]["direct"], self.keys["A"]["0"]["improved"])
        self.assertNotEqual(self.answers["A"]["binding"], self.answers["B"]["binding"])

    def test_disagreements_and_absent_outputs_kept(self):
        self.answers["B"]["ratings"][self.keys["B"]["1"]["improved"]]["complete"] = "no"
        for who in SEEDS:
            self.answers[who]["ratings"][self.keys[who]["2"]["direct"]]["supported"] = "uncertain"
        result = combine(self.samples, self.arms, self.answers)
        self.assertEqual(len(result["rows"]), 9)
        self.assertEqual(result["counts"]["original"]["no_output"], 1)
        self.assertEqual(result["counts"]["original"]["disagreement"], 1)
        self.assertEqual(result["counts"]["improved"]["disagreement"], 1)
        self.assertEqual(result["counts"]["direct"]["uncertain"], 1)

    def test_unfinished_reused_or_same_reviewer_refused(self):
        changes = (dict(name="  FIXTURE-A "), dict(ratings={}), dict(binding="stale"), dict(reviewer="A"))
        for edit in changes:
            pair = copy.deepcopy(self.answers)
            pair["B"].update(edit)
            with self.assertRaises(ValueError):
                combine(self.samples, self.arms, pair)
        self.answers["B"]["ratings"][self.keys["B"]["1"]["direct"]]["note"] = " "
        with self.assertRaises(ValueError):
            combine(self.samples, self.arms, self.answers)

    def test_changed_success_and_bad_alignment_blocked(self):
        self.arms["original"][1]["answer"] = "new output"
        with self.assertRaises(ValueError):
            packet(self.samples, self.arms, "A")
        self.arms["direct"].reverse()
        with self.assertRaises(ValueError):
            packet(self.samples, self.arms, "B")
