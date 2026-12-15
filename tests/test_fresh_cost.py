import unittest

from scripts.audit_fresh_budget import charge


class ChargeTest(unittest.TestCase):
    def setUp(self):
        self.totals = dict(generations=0, input_tokens=0, output_tokens=0, overflow=0)

    def test_excludes_fixture_and_overflow(self):
        charge(self.totals, dict(metrics={"model_calls": 3}, generation_trace=[
            dict(response=dict(backend="local", cache_hit=False, input_tokens=123, output_tokens=4)),
            dict(response=None, error="ContextLimitError: 3600")]))
        self.assertEqual(self.totals, dict(generations=1, input_tokens=123, output_tokens=4, overflow=1))

    def test_refuse_unknown_cost(self):
        for call in [dict(response=None, error="RuntimeError: interrupted"),
                     dict(response=dict(backend="replay")),
                     dict(response=dict(backend="local", cache_hit=True)),
                     dict(response=dict(backend="local", cache_hit=False, input_tokens=None))]:
            with self.assertRaises(ValueError):
                charge(self.totals, dict(generation_trace=[call]))
