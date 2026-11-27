"""验证新增原表视图确实弥补被删的公开信息，而非伪造命中或泄露答案。"""
from copy import deepcopy
import json
import unittest

from tableqa.accuracy_repair import prepare
from tableqa.data import example
from tableqa.evidence_context import answer, messages
from tableqa.models import ReplayModel
from tableqa.representation import restored_rows
from scripts.run_accuracy_study import cfg


class EvidenceContextTests(unittest.TestCase):
    def sample(self):
        return example('tabfact', 'train', 'synthetic', 'Cities', ['City', 'Count'],
                       [['A', '7'], ['B', '9']], 'A is smallest of all cities', 1)

    def plan(self, source):
        operations = [{'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'A'},
                      {'op': 'Generate_key_rows_abstract'}]
        return prepare(source, ReplayModel([{'operations': operations}]), cfg(), 'R2')

    def test_counterfactual_operand_is_preserved_but_not_marked_as_a_query_match(self):
        source = self.sample();plan = self.plan(source)
        result = answer(source, plan, ReplayModel([{'answer': 1}]), cfg())
        payload = json.loads(result['initial_messages'][1]['content'])
        self.assertEqual(len(payload['evidence']['rows']), 1)
        self.assertEqual(payload['original_table']['rows'], [['A', '7'], ['B', '9']])
        self.assertIn('not filtered query matches', payload['original_table']['scope'])
        other = deepcopy(source);other['table']['rows'][1][1] = '5'
        altered = messages(other, restored_rows(other, self.plan(other)), 'template')
        self.assertNotEqual(altered, result['initial_messages'])

    def test_references_and_annotations_do_not_enter_original_table_or_prompt(self):
        source = self.sample();plan = self.plan(source)
        dirty = deepcopy(source)
        dirty.update(reference='SECRET', highlighted_cells=[[99, 99]], answer_formulas='PRIVATE')
        self.assertEqual(messages(source, restored_rows(source, plan), 'template'),
                         messages(dirty, restored_rows(dirty, plan), 'template'))

    def test_empty_result_does_not_masquerade_as_empty_original_table(self):
        source = self.sample()
        plan = prepare(source, ReplayModel([{'operations': [
            {'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'C'},
            {'op': 'Generate_key_rows_abstract'}]}]), cfg(), 'R2')
        result = answer(source, plan, ReplayModel([{'answer': 0}]), cfg())
        payload = json.loads(result['initial_messages'][1]['content'])
        self.assertTrue(payload['empty_result'])
        self.assertEqual(len(payload['original_table']['rows']), 2)

    def test_execution_failure_has_no_qa_fallback_or_new_model_call(self):
        source = self.sample()
        bad = {'operations': [{'op': 'Select_key_rows', 'mode': 'filter', 'column': 'UNKNOWN', 'cmp': 'eq', 'value': 'A'}]}
        plan = prepare(source, ReplayModel([bad, bad]), cfg(), 'R2')
        result = answer(source, plan, ReplayModel([]), cfg())
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['generation_trace'], [])

    def test_original_values_duplicate_headers_and_null_are_preserved(self):
        source = self.sample();source['table'] = {'headers': ['x', 'x'], 'rows': [[None, 0], ['', '0']]}
        payload = json.loads(messages(source, [], 'template')[1]['content'])
        self.assertEqual(payload['original_table']['columns'], [{'column': 'c0', 'header': 'x'}, {'column': 'c1', 'header': 'x'}])
        self.assertEqual(payload['original_table']['rows'], [[None, 0], ['', '0']])


if __name__ == '__main__':
    unittest.main()
