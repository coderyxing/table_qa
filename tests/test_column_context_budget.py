"""预算审计先校准旧记录，超限必须保留，不能用候选数量代替覆盖校验。"""
from copy import deepcopy
import unittest

from scripts.check_column_context_budget import measure


class FakeTokenizer:
    """只测试控制逻辑；长度取content字符数，不冒充真实模型tokenizer。"""
    def apply_chat_template(self, messages, **kwargs):
        return list(messages[0]['content'])


class ColumnContextBudgetTests(unittest.TestCase):
    def inputs(self):
        messages = [{'role': 'user', 'content': 'old'}]
        predictions = [{'id': 'one', 'initial_messages': messages, 'generation_trace': [
            {'phase': 'qa', 'messages': messages, 'response': {'input_tokens': 3}}]}]
        candidates = [{'id': 'one', 'diagnostic_only': True, 'training_approved': False,
                       'messages': [{'role': 'user', 'content': 'new context'}]}]
        return predictions, candidates

    def test_old_count_mismatch_aborts_before_accepting_new_budget(self):
        p, c = self.inputs(); p[0]['generation_trace'][0]['response']['input_tokens'] = 4
        with self.assertRaisesRegex(ValueError, 'count mismatch'):
            measure(FakeTokenizer(), p, c)

    def test_over_budget_candidate_stays_in_report(self):
        p, c = self.inputs(); c[0]['messages'][0]['content'] = 'x' * 3585
        r = measure(FakeTokenizer(), p, c)
        self.assertEqual(r['calibrated_old_qa'], 1)
        self.assertEqual(r['candidate_over_budget'], 1)
        self.assertEqual(len(r['candidates']), 1)
        self.assertEqual(r['candidates'][0]['total_with_512_generation'], 4097)

    def test_duplicate_or_uncalibrated_candidate_rejected(self):
        p, c = self.inputs()
        with self.assertRaisesRegex(ValueError, 'Duplicate candidate'):
            measure(FakeTokenizer(), p, c + c)
        c[0]['id'] = 'different'
        with self.assertRaisesRegex(ValueError, 'calibrated historical'):
            measure(FakeTokenizer(), p, c)

    def test_changed_old_messages_and_training_approved_fixtures_rejected(self):
        p, c = self.inputs(); p = deepcopy(p)
        p[0]['generation_trace'][0]['messages'] = [{'role': 'user', 'content': 'changed'}]
        with self.assertRaisesRegex(ValueError, 'prompt differs'):
            measure(FakeTokenizer(), p, c)
        p, c = self.inputs(); c[0]['training_approved'] = True
        with self.assertRaisesRegex(ValueError, 'unapproved diagnostic'):
            measure(FakeTokenizer(), p, c)


if __name__ == '__main__':
    unittest.main()
