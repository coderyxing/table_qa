import json
import unittest

from scripts.audit_fetaqa_counts import restored_literals
from scripts.audit_tabfact_differences import screen, training_score


def prediction(rows):
    payload = dict(evidence=dict(columns=[{"header": "label"}, {"header": "count"}],
                                 rows=[dict(row_id=key, values=record) for key, record in rows]))
    msg = [dict(role="system", content=""), dict(role="user", content=json.dumps(payload))]
    return dict(status="ok", initial_messages=msg, generation_trace=[dict(messages=msg)])


class ReadoutAuditTest(unittest.TestCase):
    def test_reference_free_screen_and_separate_score(self):
        table = dict(headers=["player", "goals"], rows=[["Blue", "9"], ["Red", "8"]])
        questions = {f"table-{i}": ["blue has 1 more goal than red", "unrelated"] for i in range(32)}
        data = screen(questions, lambda _: table)
        self.assertEqual(len(data["records"]), 32)
        self.assertEqual(sum(r["checks"] for r in data["records"]), 96)
        self.assertTrue(all(not r["hypothesis"]["teacher_bound"] for r in data["records"]))
        for label in (1, 0):
            truth = {k: (v, [label, 1], "") for k, v in questions.items()}
            report = training_score(data, truth)
            self.assertEqual(sum(v["correct"] for v in report["summary"].values()), 32 * label)
        truth["table-0"] = (questions["table-0"], [2, 1], "")
        with self.assertRaises(ValueError):
            training_score(data, truth)

    def test_count_once_and_drop_question_strings(self):
        s = dict(question="How many tickets at Pine?", title="August",
                 table=dict(headers=["label", "count"], rows=[["Pine", "100"], ["August", "100"]]),
                 reference="Pine had 100 in August.", highlighted_cells=[[1, 0], [1, 1], [2, 0], [2, 1]])
        first = prediction([])
        new = prediction([("r0", ["Pine", "100"]), ("r1", ["August", "100"])])
        self.assertEqual(restored_literals(s, first, new), {" 100 ": "numeric"})
        self.assertEqual(restored_literals(s, new, new), {})
        wrong = prediction([("r1", ["August", "101"])])
        with self.assertRaises(ValueError):
            restored_literals(s, first, wrong)
        with self.assertRaises(ValueError):
            restored_literals(dict(s, highlighted_cells=[[-1, 1]]), first, new)

    def test_inconsistent_message_never_counts_as_delivery(self):
        rec = prediction([])
        rec["generation_trace"][0]["messages"] = []
        with self.assertRaises(ValueError):
            restored_literals({}, rec, prediction([]))
