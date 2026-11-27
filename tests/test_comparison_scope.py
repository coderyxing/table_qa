"""范围反例必须真实执行；只证明教学目标正确，不证明模型已学会。"""
from copy import deepcopy
import unittest

from tableqa.accuracy_repair import PLAN_RULES, qa_messages
from tableqa.comparison_scope import prepare, answer, RULES
from tableqa.core import TableState, run_plan
from tableqa.data import example
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES
from tableqa.row_abstracts import source_rows
from scripts.run_r2_training_pilot import pipeline


class ComparisonScopeTests(unittest.TestCase):
    def sample(self):
        return example('tabfact', 'train', 'synthetic', 'Cities', ['City', 'Count'],
                       [['A', '7'], ['B', '9']], 'A is smallest of all cities', 1)

    def test_extreme_before_entity_filter_preserves_counterfactual_evidence(self):
        first = self.sample()
        second = deepcopy(first)
        second['table']['rows'][1][1] = '5'
        bad = [{'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'A'},
               {'op': 'select', 'mode': 'extreme', 'column': 'c1', 'which': 'min'}, {'op': 'abstract'}]
        good = [{'op': 'select', 'mode': 'extreme', 'column': 'c1', 'which': 'min'}, {'op': 'abstract'}]
        a, _ = run_plan(TableState.from_table(first['table']), bad)
        b, _ = run_plan(TableState.from_table(second['table']), bad)
        self.assertEqual(a.rows, b.rows)  # 两个真值不同的表，被错误链压成同一证据。
        a, _ = run_plan(TableState.from_table(first['table']), good)
        b, _ = run_plan(TableState.from_table(second['table']), good)
        self.assertEqual(a.rows[0]['c0'], 'A')
        self.assertEqual(b.rows[0]['c0'], 'B')

    def test_in_retains_two_operands_while_successive_eq_means_intersection(self):
        state = TableState.from_table(self.sample()['table'])
        good, _ = run_plan(state, [{'op': 'filter', 'column': 'c0', 'cmp': 'in', 'value': ['A', 'B']}])
        bad, _ = run_plan(state, [{'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'A'},
                                  {'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'B'}])
        self.assertEqual(len(good.rows), 2)
        self.assertEqual(bad.rows, [])

    def test_actual_entry_retains_full_r2_and_exact_qa_without_reference(self):
        p, q, cfg = pipeline({'method': 'comparison-scope-train-pilot-v1'})
        source = self.sample()
        plan = {'operations': [{'op': 'Select_key_rows', 'mode': 'extreme', 'column': 'c1', 'which': 'min'},
                                {'op': 'Generate_key_rows_abstract'}]}
        value = p(source, ReplayModel([plan]), cfg)
        self.assertEqual(value['status'], 'prepared')
        self.assertEqual(value['operation_protocol'], FOUR_TYPES)
        text = value['generation_trace'][0]['messages'][0]['content']
        self.assertIn(PLAN_RULES, text)
        self.assertTrue(text.endswith(RULES))
        changed = deepcopy(source)
        changed['reference'] = 0
        again = p(changed, ReplayModel([plan]), cfg)
        self.assertEqual(value['generation_trace'][0]['messages'], again['generation_trace'][0]['messages'])
        pred = q(source, value, ReplayModel([{'answer': 1}]), cfg)
        state = TableState.from_table(source['table'])
        final, _ = run_plan(state, value['operations'])
        rows = source_rows(source, final, value['operations'])
        self.assertEqual(pred['initial_messages'], qa_messages(source, rows, 'template'))
        self.assertFalse(pred['training_approved'])

    def test_other_dataset_and_preparation_cannot_silently_enter_candidate(self):
        _, _, cfg = pipeline({'method': 'comparison-scope-train-pilot-v1'})
        source = self.sample()
        with self.assertRaises(ValueError):answer(source, {'method_hash': 'other'}, ReplayModel([]), cfg)
        source['dataset'] = 'fetaqa'
        with self.assertRaises(ValueError):prepare(source, ReplayModel([]), cfg)


if __name__ == '__main__':
    unittest.main()
