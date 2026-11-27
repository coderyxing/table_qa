"""混合长度元组的显式声明、真实计算、来源和协议隔离。"""
from copy import deepcopy
import json
import unittest

from tableqa.component_aggregation import execute_component_groupby, parse_component
from tableqa.core import TableState, ExecutionError
from tableqa.mixed_component import execute_mixed_groupby, parse_mixed_component, mixed_spec
from tableqa.component_chain import run_component_chain
from tableqa.component_runtime import predict_component_candidate
from tableqa.models import ReplayModel
from tableqa import r2_messages, r2_mixed_messages


def spec(index=0, missing=False):
    value = {'delimiter': '–', 'allowed_parts': [2, 3], 'index': index, 'label': ['wins', 'losses', 'ties'][index]}
    if missing:
        value['missing_value'] = 0
    return value


def operation():
    return {'op': 'Groupby_or_sortby_column', 'mode': 'groupby', 'by': [], 'aggregations': [
        {'fn': 'sum', 'column': 'c0', 'as': name, 'component': spec(i, i == 2)}
        for i, name in enumerate(['wins', 'losses', 'ties'])]}


class MixedComponentTests(unittest.TestCase):
    def test_mixed_complete_records_execute_without_changing_source(self):
        state = TableState.from_table({'headers': ['Record'], 'rows': [['8–3'], ['11–4–1'], ['0–0']]})
        before = deepcopy(state)
        result, audit = execute_mixed_groupby(state, operation())
        self.assertEqual(result.rows, [{'wins': 19, 'losses': 7, 'ties': 1}])
        self.assertEqual(result.lineage['g0']['ties'], {'r0:c0', 'r1:c0', 'r2:c0'})
        self.assertEqual(audit['range_correctness'], 'not_proven')
        self.assertEqual(state, before)

    def test_declared_zero_is_never_claimed_as_a_copied_character(self):
        state = TableState.from_table({'headers': ['Record'], 'rows': [['8–3'], ['11–4–0']]})
        _, audit = execute_mixed_groupby(state, operation())
        absent, copied = [x for x in audit['extractions'] if x['output_column'] == 'ties']
        self.assertEqual(absent['numeric_value'], 0)
        self.assertIsNone(absent['start'])
        self.assertIsNone(absent['end'])
        self.assertIsNone(absent['value'])
        self.assertFalse(absent['copy_verified'])
        self.assertEqual(absent['span_scope'], 'declared_missing_component')
        self.assertTrue(copied['copy_verified'])
        self.assertEqual(copied['value'], '0')
        self.assertEqual(copied['span_scope'], 'current_source_cell')

    def test_absent_component_requires_explicit_policy(self):
        self.assertEqual(parse_mixed_component('8–3', spec())[0], 8)
        with self.assertRaisesRegex(ExecutionError, 'explicit missing_value'):
            parse_mixed_component('8–3', spec(2))
        self.assertEqual(parse_mixed_component('8–3', spec(2, True))[0], 0)

    def test_dirty_or_incomplete_cells_never_use_missing_zero(self):
        for invalid in [None, '', 'N/A', '8–', '8––1', '8–3–', '8–3–1–0', '-8–3', '8–+3', '8–3 (.333)', '8-3']:
            with self.subTest(value=invalid), self.assertRaises(ExecutionError):
                parse_mixed_component(invalid, spec(2, True))

    def test_unsupported_declarations_reject_even_without_rows(self):
        state = TableState.from_table({'headers': ['Record'], 'rows': []})
        for change in [{'allowed_parts': [3, 2]}, {'allowed_parts': [2, 2]}, {'allowed_parts': [True]},
                       {'allowed_parts': []}, {'allowed_parts': [2, 4]}, {'index': True},
                       {'index': 3}, {'missing_value': False}, {'missing_value': 1}, {'delimiter': '/'}]:
            op = operation()
            op['aggregations'][2]['component'].update(change)
            with self.subTest(change=change), self.assertRaises(ExecutionError):
                execute_mixed_groupby(state, op)
        with self.assertRaisesRegex(ExecutionError, 'always-present'):
            mixed_spec(spec(0, True))

    def test_error_after_valid_rows_rolls_back(self):
        state = TableState.from_table({'headers': ['Record'], 'rows': [['8–3'], ['11–4–1'], ['N/A']]})
        original = deepcopy(state)
        with self.assertRaises(ExecutionError):
            execute_mixed_groupby(state, operation())
        self.assertEqual(state, original)

    def test_old_protocol_does_not_accept_new_parameters_and_vice_versa(self):
        state = TableState.from_table({'headers': ['Record'], 'rows': [['8–3'], ['11–4–1']]})
        with self.assertRaises(ExecutionError):
            execute_component_groupby(state, operation())
        with self.assertRaises(ExecutionError):
            parse_component('8–3–1', spec())
        with self.assertRaises(ExecutionError):
            parse_mixed_component('8–3', {'delimiter': '–', 'parts': 2, 'index': 0, 'label': 'wins'})

    def test_explicit_length_subset_is_enforced(self):
        single = spec()
        single['allowed_parts'] = [2]
        self.assertEqual(parse_mixed_component('8–3', single)[0], 8)
        with self.assertRaises(ExecutionError):
            parse_mixed_component('8–3–1', single)

    def test_r2_messages_preserve_state_and_single_task_qa_with_missing_rows(self):
        source = {'id': 'mixed', 'dataset': 'fetaqa', 'task': 'freeform', 'question': 'What is the combined record?',
                  'table': {'headers': ['Record'], 'rows': [['8–3'], ['11–4–1']]}}
        initial = r2_mixed_messages.plan_messages(source)
        self.assertEqual(initial[1], r2_messages.plan_messages(source)[1])
        self.assertTrue(initial[0]['content'].startswith(r2_messages.plan_messages(source)[0]['content']))
        plan = [operation(), {'op': 'Generate_key_rows_abstract'}]
        messages, trace = r2_mixed_messages.qa_messages(source, plan)
        payload = json.loads(messages[1]['content'])
        self.assertEqual(payload['evidence']['rows'][0]['values'], [19, 7, 1])
        self.assertEqual(payload['computations'][2]['declared_missing_component_rows'], ['r0'])
        self.assertEqual(payload['computations'][0]['declared_missing_component_rows'], [])
        scalar = [{'op': 'Generate_key_rows_abstract'}]
        self.assertEqual(r2_mixed_messages.qa_messages(source, scalar), r2_messages.qa_messages(source, scalar))
        self.assertEqual(messages[0], r2_messages.qa_messages(source, scalar)[0][0])
        _, expected = run_component_chain(TableState.from_table(source['table']), plan, component_schema='mixed-v1')
        self.assertEqual(trace, expected)
        with self.assertRaises(ExecutionError):
            run_component_chain(TableState.from_table(source['table']), plan)

    def test_runtime_repair_budget_is_shared_and_feedback_preserves_declarations(self):
        source = {'id': 'mixed', 'dataset': 'fetaqa', 'task': 'freeform', 'question': 'What is the combined record?',
                  'table': {'headers': ['Record'], 'rows': [['8–3'], ['11–4–1']]}}
        good = [operation(), {'op': 'Generate_key_rows_abstract'}]
        bad = deepcopy(good)
        del bad[0]['aggregations'][2]['component']['missing_value']
        result = predict_component_candidate(source, ReplayModel([{'operations': bad}, {'operations': good}]),
            ReplayModel([{'answer': []}, {'answer': 'must not be generated'}]), plan_variant='r2_mixed')
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['metrics']['phase_calls'], {'plan': 2, 'qa': 1})
        self.assertEqual(result['metrics']['repairs'], 1)
        self.assertEqual(result['method'], r2_mixed_messages.method_spec())
        first, repair = result['generation_trace'][:2]
        self.assertEqual(first['messages'][0], repair['messages'][0])
        self.assertIn('missing_value:0', repair['messages'][0]['content'])
        self.assertFalse(result['training_approved'])


if __name__ == '__main__':
    unittest.main()
