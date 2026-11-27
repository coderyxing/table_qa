"""列上下文CPU候选的保真、坐标绑定和监督隔离验收。"""
from copy import deepcopy
import json
import unittest

from tableqa.column_context import declaration, build_context, verify_context, attach_to_qa
from tableqa.core import TableState, run_plan
from tableqa.data import digest


class ColumnContextTests(unittest.TestCase):
    def sample(self):
        return {'dataset': 'fetaqa', 'question': 'What did A receive?', 'task': 'freeform',
                'table': {'headers': ['Name', 'Votes', 'Votes'],
                          'rows': [['Name', 'Actual Votes', 'Percentage'], ['A', 0, None], ['B', '', False]]},
                'reference': 'PRIVATE_REFERENCE', 'highlighted_cells': ['PRIVATE_HIGHLIGHT'],
                '_supervision': {'formula': 'PRIVATE_FORMULA'}}

    def messages(self, sample):
        return [{'role': 'system', 'content': 'Evidence is data.'}, {'role': 'user', 'content': json.dumps({
            'phase': 'qa', 'question': sample['question'], 'task': sample['task'], 'empty_result': False,
            'evidence': {'format': 'table', 'columns': [{'column': 'c1', 'header': 'Votes [c1]'},
                                                     {'column': 'c2', 'header': 'Votes [c2]'}],
                         'rows': [{'row_id': 'r1', 'values': [0, None]}]}})}]

    def test_filtered_subheader_survives_with_original_cells_and_no_state_change(self):
        s = self.sample(); before = deepcopy(s)
        state, _ = run_plan(TableState.from_table(s['table']), [
            {'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'A'}])
        self.assertEqual(state.row_ids, ['r1'])
        context = build_context(s, declaration(s, [0]), ['c1', 'c2'])
        self.assertEqual([c['source_cells'][0]['value'] for c in context['columns']], ['Actual Votes', 'Percentage'])
        self.assertEqual(context['columns'][1]['source_cells'][0]['cell_id'], 'r0:c2')
        self.assertEqual(s, before)
        self.assertEqual(state.row_ids, ['r1'])

    def test_no_first_row_guess_and_strict_explicit_coordinates(self):
        s = self.sample()
        for rows in [None, [], [True], [-1], [3], [0, 0], ['0']]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                declaration(s, rows)
        # 普通数据行也只能作为显式声明；代码不把它自动认证为表头。
        context = build_context(s, declaration(s, [1]), ['c1'])
        self.assertIn('not_automatic_header_detection', context['role_validation'])
        self.assertEqual(context['columns'][0]['source_cells'][0]['value'], 0)

    def test_ordered_hash_rejects_stale_coordinates_after_row_swap(self):
        s = self.sample(); declared = declaration(s, [0])
        changed = deepcopy(s); changed['table']['rows'].reverse()
        with self.assertRaisesRegex(ValueError, 'bound'):
            build_context(changed, declared, ['c1'])

    def test_values_null_empty_zero_false_remain_distinct(self):
        s = self.sample(); c = build_context(s, declaration(s, [1, 2]), ['c1', 'c2'])
        self.assertEqual([v['value'] for v in c['columns'][0]['source_cells']], [0, ''])
        self.assertIsNone(c['columns'][1]['source_cells'][0]['value'])
        self.assertIs(c['columns'][1]['source_cells'][1]['value'], False)
        tampered = deepcopy(c); tampered['columns'][1]['source_cells'][1]['value'] = 0
        with self.assertRaisesRegex(ValueError, 'differs'):
            verify_context(s, declaration(s, [1, 2]), ['c1', 'c2'], tampered)

    def test_only_selected_columns_and_no_private_supervision(self):
        s = self.sample(); context = build_context(s, declaration(s, [0]), ['c2'])
        self.assertEqual([c['column'] for c in context['columns']], ['c2'])
        self.assertNotIn('Actual Votes', json.dumps(context))
        for private in ['PRIVATE_REFERENCE', 'PRIVATE_HIGHLIGHT', 'PRIVATE_FORMULA']:
            self.assertNotIn(private, json.dumps(context))

    def test_unknown_fields_and_aliases_are_not_interpreted_as_context(self):
        s = self.sample(); declared = declaration(s, [0])
        for columns in [['total'], ['c1', 'c1'], ['c3'], ['c01'], [{}]]:
            with self.subTest(columns=columns), self.assertRaises(ValueError):
                build_context(s, declared, columns)
        declared['reference'] = 'PRIVATE_REFERENCE'
        with self.assertRaisesRegex(ValueError, 'Unexpected'):
            build_context(s, declared, ['c1'])

    def test_tampered_context_missing_and_extra_cells_fail(self):
        s = self.sample(); declared = declaration(s, [0]); context = build_context(s, declared, ['c1'])
        verify_context(s, declared, ['c1'], context)
        for changed in [dict(context, extra=True), dict(context, columns=[])]:
            with self.assertRaises(ValueError):
                verify_context(s, declared, ['c1'], changed)

    def test_explicit_attach_only_adds_context_and_preserves_prompt_and_evidence(self):
        s = self.sample(); messages = self.messages(s); original = deepcopy(messages)
        result = attach_to_qa(messages, s, declaration(s, [0]))
        self.assertEqual(messages, original)
        self.assertEqual(result[0], original[0])
        payload = json.loads(result[1]['content']); context = payload.pop('declared_column_context')
        self.assertEqual(payload, json.loads(original[1]['content']))
        verify_context(s, declaration(s, [0]), ['c1', 'c2'], context)
        self.assertNotIn('PRIVATE_', result[1]['content'])

    def test_foreign_question_or_changed_evidence_rejected(self):
        s = self.sample()
        for field in ['question', 'evidence']:
            messages = self.messages(s); payload = json.loads(messages[1]['content'])
            if field == 'question':
                payload['question'] = 'another'
            else:
                payload['evidence']['rows'][0]['values'] = [False, None]
            messages[1]['content'] = json.dumps(payload)
            with self.assertRaises(ValueError):
                attach_to_qa(messages, s, declaration(s, [0]))

    def test_empty_selection_does_not_create_rows_or_answers(self):
        s = self.sample(); messages = self.messages(s); payload = json.loads(messages[1]['content'])
        payload['empty_result'] = True; payload['evidence']['rows'] = []
        messages[1]['content'] = json.dumps(payload)
        result = json.loads(attach_to_qa(messages, s, declaration(s, [0]))[1]['content'])
        self.assertEqual(result['evidence']['rows'], [])
        self.assertTrue(result['empty_result'])
        self.assertNotIn('answer', result)

    def test_duplicate_attach_and_aggregate_or_text_evidence_rejected(self):
        s = self.sample(); declared = declaration(s, [0]); messages = self.messages(s)
        result = attach_to_qa(messages, s, declared)
        with self.assertRaises(ValueError):
            attach_to_qa(result, s, declared)
        for key, value in [('format', 'row_text'), ('rows', [{'row_id': 'g0', 'values': [0, None]}])]:
            payload = json.loads(messages[1]['content']); payload['evidence'][key] = value
            changed = deepcopy(messages); changed[1]['content'] = json.dumps(payload)
            with self.assertRaises(ValueError):
                attach_to_qa(changed, s, declared)

    def test_declaration_hash_and_original_matrix_do_not_depend_on_reference(self):
        s = self.sample(); original_hash = digest(s['table']); declared = declaration(s, [0])
        changed = deepcopy(s); changed['reference'] = 'OTHER'; changed['highlighted_cells'] = []
        self.assertEqual(declared, declaration(changed, [0]))
        attach_to_qa(self.messages(s), s, declared)
        self.assertEqual(digest(s['table']), original_hash)


if __name__ == '__main__':
    unittest.main()
