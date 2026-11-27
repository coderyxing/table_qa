import json
import unittest
from scripts.audit_fetaqa_evidence import coverage


class EvidenceAuditTests(unittest.TestCase):
    def test_header_offset_and_duplicate_cells(self):
        s = {'dataset': 'fetaqa', 'id': 'x', 'table': {'headers': ['Name'], 'rows': [['A'], ['B']]},
             'highlighted_cells': [[0, 0], [2, 0], [2, 0]]}
        p = {'dataset': 'fetaqa', 'id': 'x', 'status': 'ok', 'initial_messages': [{},
             {'content': json.dumps({'evidence': {'format': 'table', 'columns': [{'column': 'c0'}],
                 'rows': [{'row_id': 'r1', 'values': ['B']}]}, 'empty_result': False})}]}
        r = coverage(s, p)
        self.assertEqual(r['annotated_data_cells'], 1)
        self.assertEqual(r['header_annotations'], 1)
        self.assertTrue(r['all_annotated_data_cells_visible'])
        p['initial_messages'] = []
        self.assertFalse(coverage(s, p)['all_annotated_data_cells_visible'])
        s['highlighted_cells'] = [[3, 0]]
        with self.assertRaises(ValueError):
            coverage(s, p)
