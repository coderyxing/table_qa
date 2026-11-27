"""训练标注边界、来源计数及提示／目标隔离。"""
from copy import deepcopy
import json
import unittest
from tableqa.data import example
from tableqa.accuracy_repair import official_qa_record
from tableqa.qa_views import paired_qa_records
from scripts.run_accuracy_study import cfg


class QAViewsTests(unittest.TestCase):
    def sample(self):
        s = example('fetaqa', 'train', 'q', 't', ['Year', 'Name'],
                    [['2000', 'A'], ['2001', 'B']], 'Who appeared in 2001?', 'SECRET')
        s['highlighted_cells'] = [[2, 1], [2, 1]]
        return s

    def test_views_preserve_source_prompt_target_and_coordinate_offset(self):
        s = self.sample(); anchor = official_qa_record(s, cfg())
        records = paired_qa_records(s, cfg(), anchor)
        self.assertEqual(records[0]['messages'], anchor['messages'])
        self.assertEqual({r['id'] for r in records}, {'q'})
        self.assertEqual(len({r['training_method_hash'] for r in records}), 1)
        for r in records:
            self.assertEqual(r['target'], anchor['target'])
            self.assertNotIn('SECRET', str(r['messages']))
            self.assertFalse(r['teacher_chain_supervision'])
        selected = json.loads(records[1]['messages'][1]['content'])['evidence']
        self.assertEqual(selected['rows'], [{'row_id': 'r1', 'values': ['2001', 'B']}])
        self.assertEqual(len(selected['columns']), 2)
        changed = deepcopy(s); changed['reference'] = 'OTHER'
        self.assertEqual(records[1]['messages'], paired_qa_records(changed, cfg(),
            official_qa_record(changed, cfg()))[1]['messages'])

    def test_reject_nontrain_missing_annotations_and_changed_anchor(self):
        s = self.sample(); anchor = official_qa_record(s, cfg())
        changed = deepcopy(anchor); changed['target'] = 'wrong'
        with self.assertRaises(ValueError): paired_qa_records(s, cfg(), changed)
        s['highlighted_cells'] = []
        with self.assertRaises(ValueError): paired_qa_records(s, cfg(), official_qa_record(s, cfg()))
        s['split'] = 'validation'
        with self.assertRaises(ValueError): paired_qa_records(s, cfg(), anchor)

    def test_header_only_requires_explicit_policy_and_remains_distinct(self):
        s = self.sample(); s['highlighted_cells'] = [[0, 1]]
        anchor = official_qa_record(s, cfg())
        with self.assertRaises(ValueError): paired_qa_records(s, cfg(), anchor)
        records = paired_qa_records(s, cfg(), anchor, header_only_policy='full')
        self.assertEqual(records[0]['messages'], records[1]['messages'])
        self.assertEqual(records[1]['training_view'], 'header_only_full_table')
        s['highlighted_cells'] = []
        with self.assertRaises(ValueError):
            paired_qa_records(s, cfg(), official_qa_record(s, cfg()), header_only_policy='full')
