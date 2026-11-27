"""结构压缩必须保持单元格、路径、空值以及原文本精确可还原。"""
import json
import unittest

from tests import test_hitab as fixtures
from tableqa.hitab_serialization import compact_payload, restore_payload, header
from tableqa.hitab_pipeline import qa_messages
from tableqa.core import TableState, run_plan
from tableqa.row_abstracts import source_rows
from tableqa.inference import public
from tableqa.hitab import encode_table


class HiTabSerializationTests(unittest.TestCase):
    def test_header_delimiter_in_original_text_and_empty_paths(self):
        value = 'raw c1; top paths='+json.dumps([[{'cell': 'r0:c1',
            'value': 'name; left header cells=not a separator'}]], ensure_ascii=False, separators=(',', ':'))
        self.assertEqual(header(header(value), True), value)
        self.assertEqual(header(header('raw c0; top paths=[]'), True), 'raw c0; top paths=[]')

    def test_raw_cells_are_not_recursively_rewritten(self):
        payload = {'state': {'original_headers': {'c0': 'raw c0; top paths=[]',
                    'c1': '@left_header_paths'}, 'columns': ['c0', 'c1'],
                    'rows': [['[{"cell":"r0:c0","value":"literal"}]', '[]'],
                             [None, '[]'], [0, '[]'], ['', '[]']]}}
        compact = compact_payload(payload, 1)
        self.assertEqual(restore_payload(compact, 1), payload)
        self.assertEqual(compact['state']['rows'][0][0], payload['state']['rows'][0][0])
        self.assertEqual(compact['state']['rows'][0][1], [])

    def test_aggregate_named_as_original_structure_column_is_still_numeric(self):
        sample = fixtures.HiTabAdapterTests().sample()
        # 用已知的两条数值行及真实执行器产生聚合，不假造QA证据。
        raw = fixtures.raw_table()
        raw['texts'][3][1] = 4
        sample['table'], sample['_hitab'] = encode_table(raw)
        operations = [{'op': 'filter', 'column': 'c0', 'cmp': 'in',
                       'value': ['2020', '2021'], 'type': 'text'},
                      {'op': 'group_aggregate', 'by': [],
                       'aggregations': [{'fn': 'sum', 'column': 'c1', 'as': 'c3'}]},
                      {'op': 'abstract'}]
        state, _ = run_plan(TableState.from_table(sample['table']), operations)
        rows = source_rows(public(sample), state, operations)
        messages = qa_messages(sample, rows)
        payload = json.loads(messages[1]['content'])
        self.assertEqual(payload['evidence']['rows'][0]['values'], [6])


if __name__ == '__main__':
    unittest.main()
