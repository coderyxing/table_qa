from copy import deepcopy
import json
from pathlib import Path
import unittest

from scripts.preflight_hitab_empty_matrix import clean, paired_readout, route
from scripts.run_fresh_validation import PLAN_FIXTURE, ReplayModel, cfg, prepare_selected
from tableqa.hitab import encode_table, restore_table
from tests.test_hitab_left_nodes import sample


class EmptyMatrixTest(unittest.TestCase):
    def setUp(self):
        self.policy = json.loads(Path("configs/retained_method_20261123.json").read_bytes())
        self.s = dict(sample(), id="detached", task="short", title="Synthetic",
                      question="How many females are seniors?")
        raw = restore_table(self.s["table"], self.s["_hitab"])
        for r in (2, 5):
            raw["texts"][r][0] = "seniors"
        self.s["table"], self.s["_hitab"] = encode_table(raw)
        self.p = prepare_selected(clean(self.s), ReplayModel([PLAN_FIXTURE]), cfg(), self.policy)
        self.p["operations"] = [dict(op="filter", column="c0", cmp="eq", type="text", value=v)
                                for v in ("females", "seniors")] + [dict(op="abstract")]

    def run_case(self, *answers):
        return paired_readout(self.s, self.p, ReplayModel([{"answer": a} for a in answers]), self.policy)

    def test_decision_is_public_and_left_axis_only(self):
        before = deepcopy([self.s, self.p])
        msgs, proof = route(self.s, self.p)
        self.assertEqual(proof["added_rows"], ["r5"])
        self.assertNotIn("PRIVATE", repr((msgs, proof)))
        self.assertEqual((msgs, proof), route(clean(self.s), self.p))
        self.assertEqual(before, [self.s, self.p])
        self.assertIsNone(route(dict(self.s, question="Unknown topic"), self.p))
        self.assertIsNone(route(self.s, dict(self.p, operations=self.p["operations"][1:])))
        with self.assertRaises(ValueError):
            route(self.s, dict(self.p, id="changed"))

    def test_same_prompt_separate_generation_and_unchanged_original(self):
        result = self.run_case([11], [12], [13])
        self.assertEqual(result["parent"]["improved"]["answer"], [11])
        self.assertEqual(result["parent"]["direct"]["answer"], [12])
        self.assertEqual(result["candidate"]["answer"], [13])
        self.assertEqual(result["candidate"]["initial_messages"],
                         result["parent"]["direct"]["initial_messages"])
        evidence = json.loads(result["candidate"]["initial_messages"][1]["content"])["evidence"]
        self.assertIs(evidence["rows"][5][1], False)
        self.assertIsNone(evidence["rows"][3][1])
        self.assertEqual(len(evidence["rows"][0]), 2)

    def test_existing_budget_exhaustion_is_not_a_new_retry(self):
        self.p["metrics"]["repairs"] = 1
        result = self.run_case([11], [12], "invalid", [99])
        self.assertEqual(result["candidate"]["status"], "failed")
        self.assertEqual(len(result["candidate"]["generation_trace"]), 1)

    def test_no_new_call_when_nonempty_or_preparation_failed(self):
        self.p["operations"] = self.p["operations"][1:]
        result = self.run_case([7], [5])
        self.assertIs(result["candidate"], result["parent"]["improved"])
        self.assertIsNone(result["witness"])
        self.p.update(status="failed", failure={"type": "ExecutionError"})
        failed = self.run_case([13], [14])
        self.assertIsNone(failed["witness"])
        self.assertIs(failed["candidate"], failed["parent"]["improved"])
        self.assertEqual(failed["candidate"]["answer"], [14])
