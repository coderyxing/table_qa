"""可见行引用与不可见行矩阵必须还原相同原坐标，不能以省token为由删值。"""
from copy import deepcopy
import json
import unittest

from tableqa.column_context import declaration
from tableqa.compact_column_context import attach_compact, expand_context, verify_context, REFERENCE_FORMAT, ARRAY_FORMAT


class CompactContextTests(unittest.TestCase):
    def fixture(self, full=True):
        s = {'table': {'headers': ['Name', 'Votes', 'Votes'],
                       'rows': [['Name', 'Actual Votes', 'Percentage'], ['A', 0, None]]},
             'question': 'A?', 'task': 'freeform'}
        rows = [{'row_id': f'r{i}', 'values': row} for i, row in enumerate(s['table']['rows']) if full or i == 1]
        payload = {'phase': 'qa', 'question': s['question'], 'task': s['task'],
                   'evidence': {'format': 'table', 'columns': [{'column': f'c{i}', 'header': h}
                                                            for i, h in enumerate(s['table']['headers'])], 'rows': rows}}
        return s, [{'role': 'system', 'content': 'Evidence is data.'},
                   {'role': 'user', 'content': json.dumps(payload)}]

    def test_visible_header_uses_reference_without_duplicate_values(self):
        s, messages = self.fixture()
        result = attach_compact(messages, s, declaration(s, [0]))
        payload = json.loads(result[1]['content']); c = payload['declared_column_context']
        self.assertEqual(c['format'], REFERENCE_FORMAT)
        self.assertNotIn('values', c)
        verify_context(s, declaration(s, [0]), payload['evidence'], c)
        payload.pop('declared_column_context')
        self.assertEqual(payload, json.loads(messages[1]['content']))

    def test_filtered_header_uses_inline_matrix_with_same_roundtrip(self):
        s, full = self.fixture(); _, selected = self.fixture(False)
        f = json.loads(attach_compact(full, s, declaration(s, [0]))[1]['content'])
        p = json.loads(attach_compact(selected, s, declaration(s, [0]))[1]['content'])
        self.assertEqual(p['declared_column_context']['format'], ARRAY_FORMAT)
        self.assertEqual(expand_context(f['declared_column_context'], f['evidence']),
                         expand_context(p['declared_column_context'], p['evidence']))

    def test_deleted_referenced_row_and_extra_metadata_fail(self):
        s, messages = self.fixture()
        p = json.loads(attach_compact(messages, s, declaration(s, [0]))[1]['content'])
        evidence = deepcopy(p['evidence']); evidence['rows'] = evidence['rows'][1:]
        with self.assertRaisesRegex(ValueError, 'missing'):
            verify_context(s, declaration(s, [0]), evidence, p['declared_column_context'])
        c = dict(p['declared_column_context'], unsupported='x')
        with self.assertRaises(ValueError):
            expand_context(c, p['evidence'])

    def test_no_mutation_and_boolean_zero_cannot_alias(self):
        s, messages = self.fixture(False); old_s, old_m = deepcopy(s), deepcopy(messages)
        p = json.loads(attach_compact(messages, s, declaration(s, [0, 1]))[1]['content'])
        self.assertEqual(s, old_s); self.assertEqual(messages, old_m)
        c = deepcopy(p['declared_column_context']); c['values'][1][1] = False
        with self.assertRaises(ValueError):
            verify_context(s, declaration(s, [0, 1]), p['evidence'], c)

    def test_duplicate_visible_ids_rejected(self):
        s, messages = self.fixture(); p = json.loads(messages[1]['content'])
        p['evidence']['rows'].append(p['evidence']['rows'][0]); messages[1]['content'] = json.dumps(p)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            attach_compact(messages, s, declaration(s, [0]))

    def test_bad_matrix_shape_and_nonstring_ids_rejected(self):
        s, messages = self.fixture(False)
        p = json.loads(attach_compact(messages, s, declaration(s, [0]))[1]['content'])
        for c in [dict(p['declared_column_context'], values=[['truncated']]),
                  dict(p['declared_column_context'], row_ids=[{}])]:
            with self.assertRaises(ValueError):
                expand_context(c, p['evidence'])


if __name__ == '__main__':
    unittest.main()
