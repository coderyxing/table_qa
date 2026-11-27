"""预算策略只能用输入长度选路，不能窥视答案或破坏原路径。"""
from copy import deepcopy
import unittest

from tableqa.budget_rescue import decide, route, prepare, initial_messages
from tableqa.hitab_pipeline import prepare as original_prepare
from tableqa.hitab_teacher_context import prepare as compact_prepare
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg
from tests.test_hitab import HiTabAdapterTests


class Lengths:
    def __init__(self, *values):
        self.values = iter(values)
        self.calls = 0

    def apply_chat_template(self, messages, **kwargs):
        self.calls += 1
        return [0]*next(self.values)


class BudgetRescueTests(unittest.TestCase):
    def sample(self):
        return HiTabAdapterTests().sample()

    def test_exact_budget_keeps_original_and_two_overflows_remain_failures(self):
        self.assertEqual(decide(3584, 1000), 'baseline')
        self.assertEqual(decide(3585, 3584), 'compact')
        self.assertEqual(decide(3585, 3585), 'baseline')
        self.assertEqual(decide(1200, 1300), 'baseline')

    def test_invalid_limits_and_token_types_are_rejected(self):
        for args in [(True, 100), (-1, 2), (2, 1, 0), (2, 1, True)]:
            with self.assertRaises(ValueError):
                decide(*args)

    def test_under_budget_path_is_identical_and_never_builds_alternative(self):
        source = self.sample();tokenizer = Lengths(100)
        plan = {'operations': [{'op': 'Generate_key_rows_abstract'}]}
        expected = original_prepare(source, ReplayModel([plan]), cfg())
        actual = prepare(source, ReplayModel([plan]), cfg(), tokenizer)
        self.assertEqual(actual['generation_trace'][0]['messages'], initial_messages(source, cfg()))
        self.assertEqual(actual['generation_trace'][0]['messages'], expected['generation_trace'][0]['messages'])
        self.assertEqual(actual['operations'], expected['operations'])
        self.assertEqual(actual['budget_route']['branch'], 'baseline')
        self.assertEqual(tokenizer.calls, 1)

    def test_overflow_path_uses_existing_alternative_without_extra_model_call(self):
        source = self.sample();tokenizer = Lengths(4000, 3000)
        plan = {'operations': [{'op': 'Generate_key_rows_abstract'}]}
        expected = compact_prepare(source, ReplayModel([plan]), cfg())
        actual = prepare(source, ReplayModel([plan]), cfg(), tokenizer)
        self.assertEqual(actual['generation_trace'][0]['messages'], expected['generation_trace'][0]['messages'])
        self.assertEqual(actual['metrics']['model_calls'], 1)
        self.assertEqual(actual['budget_route']['branch'], 'compact')

    def test_hidden_answers_cannot_change_route(self):
        source = self.sample();changed = deepcopy(source)
        changed['reference'] = ['NEW_HIDDEN_REFERENCE']
        self.assertEqual(route(source, cfg(), Lengths(4000, 3000)),
                         route(changed, cfg(), Lengths(4000, 3000)))

    def test_shared_repair_stays_in_the_branch_selected_before_generation(self):
        source = self.sample();tokenizer = Lengths(4000, 3000)
        plan = {'operations': [{'op': 'Generate_key_rows_abstract'}]}
        actual = prepare(source, ReplayModel(['{}', plan]), cfg(), tokenizer)
        self.assertEqual(actual['metrics']['repairs'], 1)
        self.assertEqual(actual['metrics']['model_calls'], 2)
        self.assertEqual(tokenizer.calls, 2)
        self.assertEqual(actual['generation_trace'][0]['messages'][0], actual['generation_trace'][1]['messages'][0])


if __name__ == '__main__':
    unittest.main()
