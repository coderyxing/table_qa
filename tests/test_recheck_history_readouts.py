import unittest

from scripts.recheck_history_readouts import replacement
from tableqa.data import digest


class IncrementalHistoryTests(unittest.TestCase):
    def setUp(self):
        self.samples = [dict(id=i, dataset="hitab") for i in (0, 1)]
        self.controls = [dict(s, answer="0") for s in self.samples]
        self.plans = [dict(id=0, status="failed"),
                      dict(id=1, status="prepared", metrics=dict(repairs=0))]
        self.new = dict(self.samples[1], answer="1", common_preparation_hash=digest(self.plans[1]),
                        generation_trace=[dict(response=dict(input_tokens=24, output_tokens=5)),
                                          dict(response=dict(input_tokens=35, output_tokens=7))],
                        metrics=dict(qa=dict(input_tokens=59, output_tokens=12)))

    def apply(self, *pairs):
        return replacement(self.controls, self.samples, self.plans, list(pairs))

    def test_recovery_preserved_and_repair_charged(self):
        changed, cost = self.apply((1, self.new))
        self.assertIs(self.controls[0], changed[0])
        self.assertEqual(changed[1]["answer"], "1")
        self.assertEqual(self.controls[1]["answer"], "0")
        self.assertEqual(cost, dict(calls=2, retries=1, input_tokens=59, output_tokens=12))

    def test_no_duplicate_or_ineligible_intervention(self):
        for pairs in ([], [(1, self.new)] * 2, [(0, self.new)], [(-1, self.new)],
                      [(True, self.new)], [(1, dict(self.new, id=3))],
                      [(1, dict(self.new, common_preparation_hash="other"))]):
            with self.assertRaises(ValueError):
                self.apply(*pairs)

    def test_no_reuse_of_repair_or_silent_token_change(self):
        self.new["metrics"]["qa"]["input_tokens"] -= 1
        with self.assertRaises(ValueError):
            self.apply((1, self.new))
        self.new["metrics"]["qa"]["input_tokens"] += 1
        self.plans[1]["metrics"]["repairs"] = 1
        self.new["common_preparation_hash"] = digest(self.plans[1])
        with self.assertRaises(ValueError):
            self.apply((1, self.new))
