import json
import unittest
from copy import deepcopy
from tempfile import TemporaryDirectory
from pathlib import Path

from scripts.audit_fresh_boundaries import audit, boundary, confusion, transitions


def prepared(ids):
    after = dict(row_ids=ids, rows=[{"value": "x"} for _ in ids])
    plan = dict(status="prepared", trace=[dict(operation={"op": "abstract"}, after=after)],
                evidence=["r1:c2"], row_abstracts=[])
    payload = dict(question="question", phase="qa", empty_result=not ids,
                   evidence={"rows": [{"row_id": row} for row in ids]})
    answer = dict(status="ok", initial_messages=[dict(role="user", content=json.dumps(payload))])
    return plan, dict(original=answer, improved=deepcopy(answer))


class TestFreshBoundaries(unittest.TestCase):
    def test_execution_reads_are_not_delivered_rows(self):
        self.assertEqual(boundary(*prepared([]), "question"), "empty_delivery")
        self.assertEqual(boundary(*prepared(["g0"]), "question"), "nonempty_delivery")

    def test_no_qa_before_recovery(self):
        old = dict(status="failed", generation_trace=[])
        args = (dict(status="failed"), dict(original=old, improved=dict(status="ok")), "question")
        self.assertEqual(boundary(*args), "failed_plan")
        old["generation_trace"].append({})
        with self.assertRaises(ValueError):
            boundary(*args)

    def test_reject_wrong_delivery(self):
        plan, answers = prepared(["r1", "r3"])
        plan["trace"][-1]["after"]["row_ids"].reverse()
        with self.assertRaises(ValueError):
            boundary(plan, answers, "question")
        with self.assertRaises(ValueError):
            boundary(*prepared(["r0", "r0"]), "question")
        with self.assertRaises(ValueError):
            boundary(*prepared(["r0"]), "another question")
        plan, answers = prepared([])
        for arm in answers.values():
            msg = arm["initial_messages"][0]
            msg["content"] = msg["content"].replace("true", "false")
        with self.assertRaises(ValueError):
            boundary(plan, answers, "question")

    def test_no_changes_outside_trigger(self):
        plan, answers = prepared(["r0"])
        answers["improved"]["answer"] = [1]
        with self.assertRaises(ValueError):
            boundary(plan, answers, "question")

    def test_failure_distinct_from_a_false_prediction(self):
        samples = [dict(reference=v) for v in (0, 1, 1, 0, 0, 1)]
        answers = [dict(status="ok", answer=v) for v in (0, 1, 0, 1)]
        answers += [dict(status="failed", answer=None)] * 2
        self.assertEqual(confusion(samples, answers),
                         dict(tn=1, tp=1, fp=1, fn=1, failed_false=1, failed_true=1))
        answers[0]["answer"] = False
        with self.assertRaises(ValueError):
            confusion(samples, answers)

    def test_paired_counts_include_all_outcomes(self):
        self.assertEqual(transitions([0, 1, 1, 0, 0], [0, 1, 0, 1, 1]),
                         dict(both_wrong=1, both_correct=1, direct_only=1, improved_only=2))
        with self.assertRaises(ValueError):
            transitions([1, 0], [0])
        with self.assertRaises(ValueError):
            transitions([1], [0.5])

    def test_refuse_changed_seal(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "fresh-verified.sha256").write_bytes(b"bad seal")
            with self.assertRaisesRegex(ValueError, "seal"):
                audit(folder / "fresh-v1")
