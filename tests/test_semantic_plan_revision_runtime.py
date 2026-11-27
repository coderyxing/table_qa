"""真实复核验收必须保留实际token张量及来源，不能用fixture冒充。"""
from copy import deepcopy
import unittest

from scripts.run_semantic_plan_revision import tokens


class Tokenizer:
    def apply_chat_template(self, *args, **kwargs): return [1, 2]
    def decode(self, values, **kwargs): return '{"operations":[]}'


class SemanticPlanRevisionRuntimeTests(unittest.TestCase):
    def fixture(self):
        return {'messages': [], 'response': {'input_token_ids': [1, 2], 'output_token_ids': [3, 4],
                'input_tokens': 2, 'output_tokens': 2, 'raw_text': '{"operations":[]}', 'text': '{"operations":[]}'}}

    def test_actual_encoding_and_decoding_pass(self): tokens(self.fixture(), Tokenizer())

    def test_missing_or_inconsistent_tensors_and_synthetic_records_fail(self):
        original = self.fixture()
        for field, value in [('input_token_ids', [2, 1]), ('output_tokens', 1),
                             ('raw_text', 'not actual decoding'), ('synthetic', True)]:
            entry = deepcopy(original); entry['response'][field] = value
            with self.assertRaises(ValueError): tokens(entry, Tokenizer())
        entry = deepcopy(original); del entry['response']['output_token_ids']
        with self.assertRaises(ValueError): tokens(entry, Tokenizer())


if __name__ == '__main__': unittest.main()
