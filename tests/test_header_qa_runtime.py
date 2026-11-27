"""运行入口的消息守卫、基线停止条件和真实CPU张量token审计。"""
from copy import deepcopy
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
import unittest


path = Path(os.environ.get('HEADER_RUNNER', Path(__file__).resolve().parents[1] / 'scripts/run_header_qa_development.py'))
spec = importlib.util.spec_from_file_location('_header_qa_runtime', path)
runtime = importlib.util.module_from_spec(spec); spec.loader.exec_module(runtime)


class HeaderRuntimeTests(unittest.TestCase):
    def test_wrong_first_message_stops_before_backend_call_and_cap_is_enforced(self):
        class Backend:
            calls = 0
            def generate(self, messages):
                self.calls += 1
                return {'text': 'x'}
        b = Backend(); guard = runtime.FirstMessageGuard(b, ['expected'], 1)
        with self.assertRaises(AssertionError):
            guard.generate(['different'])
        self.assertEqual(b.calls, 0)
        guard.generate(['expected'])
        with self.assertRaises(AssertionError):
            guard.generate(['repair'])
        self.assertEqual(b.calls, 1)

    def test_changed_baseline_answer_stops(self):
        old = {'id': 'synthetic', 'status': 'ok', 'answer': 'A', 'failure': None,
               'initial_messages': [], 'common_preparation_hash': 'x', 'generation_trace': []}
        runtime.anchor([old], [old])
        changed = deepcopy(old); changed['answer'] = 'B'
        with self.assertRaisesRegex(AssertionError, 'anchor mismatch'):
            runtime.anchor([changed], [old])

    @unittest.skipUnless(importlib.util.find_spec('torch'), 'optional torch dependency not installed locally')
    def test_token_audit_hook_preserves_real_cpu_tensor_and_records_exact_ids(self):
        import torch
        class Backend:
            def __init__(self):
                self.model = SimpleNamespace(generate=self.native)
            def native(self, input_ids):
                return torch.cat([input_ids, torch.tensor([[3, 4]])], dim=1)
            def generate(self, messages):
                out = self.model.generate(input_ids=torch.tensor([[1, 2]]))
                assert out.tolist() == [[1, 2, 3, 4]]
                return {'text': 'fixture', 'input_tokens': 2, 'output_tokens': 2}
        audited = runtime.TokenAuditedModel(Backend())
        response = audited.generate(['fixture-only-not-model-inference'])
        self.assertEqual(response['input_token_ids'], [1, 2])
        self.assertEqual(response['output_token_ids'], [3, 4])


if __name__ == '__main__':
    unittest.main()
