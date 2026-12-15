import unittest
from copy import deepcopy

from tableqa.freeform_replay import same_freeform_report


class FreeformReplayTests(unittest.TestCase):
    def setUp(self):
        self.obj = dict(scores=dict(development=dict(
            repeats=1000, seed=2078, metrics=dict(
                sacrebleu=dict(a=27.978844298868587, b=29.84, ci95=[0.3033509423729269, 3.95]),
                rougeL_f1=dict(a=0.49, b=0.52, difference_b_minus_a=0.03)))))

    def test_finite_metric_roundoff(self):
        copy = deepcopy(self.obj)
        pair = copy["scores"]["development"]["metrics"]
        pair["sacrebleu"]["a"] = 27.9788442988686
        pair["sacrebleu"]["ci95"][0] = 0.30335094237293064
        pair["rougeL_f1"]["difference_b_minus_a"] += 3e-16
        self.assertTrue(same_freeform_report(self.obj, copy))
        pair["rougeL_f1"]["difference_b_minus_a"] += 2e-12
        self.assertFalse(same_freeform_report(self.obj, copy))

    def test_fail_closed_for_schema_counts_and_flags(self):
        for key, value in (("repeats", 999), ("seed", 2078.0), ("extra", "text")):
            copy = deepcopy(self.obj)
            copy["scores"]["development"][key] = value
            self.assertFalse(same_freeform_report(self.obj, copy))
        copy = deepcopy(self.obj)
        copy["scores"]["development"]["metrics"]["sacrebleu"]["ci95"].reverse()
        self.assertFalse(same_freeform_report(self.obj, copy))
        self.assertFalse(same_freeform_report([1], [True]))
        self.assertFalse(same_freeform_report([1], [1, 1]))
        self.assertFalse(same_freeform_report(dict(a=1.0), dict(a=1.0 + 5e-14)))

    def test_nonfinite_not_accepted_even_if_identical(self):
        for val in (float("inf"), -float("inf"), float("nan")):
            self.obj["scores"]["development"]["metrics"]["sacrebleu"]["a"] = val
            self.assertFalse(same_freeform_report(self.obj, self.obj))
