import json
from pathlib import Path
import unittest

from tableqa.accuracy import direct_preparation
from tableqa.core import number
from tableqa.evidence_scope import ComparisonScope, check_scope, evidence_arms, guarded_messages


class ComparisonScopeTest(unittest.TestCase):
    def sample(self, rival):
        return {
            'id': 'synthetic', 'dataset': 'tabfact', 'task': 'verification',
            'question': 'A recorded the lowest speed among the listed entrants.',
            'table': {'headers': ['racer', 'speed', 'venue'],
                      'rows': [['A', '100', 'X'], ['B', rival, 'X'], ['C', '80', 'Y']]},
        }

    def preparation(self, filter_rows=True, project=False):
        ops = []
        if filter_rows:
            ops.append({'op': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'A', 'type': 'text'})
        if project:
            ops.append({'op': 'project', 'columns': ['c0']})
        return {'status': 'prepared', 'operations': [*ops, {'op': 'abstract'}]}

    def test_scope_sensitive_rival_pairs(self):
        scope = ComparisonScope(('r0', 'r1', 'r2'), ('c0', 'c1'))
        before, after = [], []
        for rival in ('110', '90', '100'):
            sample = self.sample(rival)
            sample['table']['rows'].pop()
            pair_scope = ComparisonScope(scope.row_ids[:2], scope.columns)
            full, arms = evidence_arms(sample, self.preparation(project=True), pair_scope)
            self.assertEqual(check_scope(full, arms['original'], pair_scope)['status'], 'insufficient_scope')
            self.assertEqual(check_scope(full, arms['rows'], pair_scope)['status'], 'insufficient_scope')
            self.assertEqual(check_scope(full, arms['columns'], pair_scope)['status'], 'insufficient_scope')
            messages, audit = guarded_messages(sample, self.preparation(project=True), pair_scope,
                                                include_metadata=True)
            self.assertEqual(audit['status'], 'insufficient_scope')
            payload = json.loads(messages[1]['content'])
            self.assertEqual(payload['comparison_scope']['row_ids'], ['r0', 'r1'])
            self.assertNotIn('venue', messages[1]['content'])
            self.assertEqual(check_scope(full, arms['both'], pair_scope)['status'], 'scope_covered')
            before.append(arms['original'])
            after.append(payload)
        self.assertEqual(before[0], before[1])
        self.assertEqual(before[1], before[2])
        self.assertNotEqual(after[0], after[1])
        self.assertNotEqual(after[1], after[2])

    def test_range_sensitivity_dataset(self):
        fixture = Path(__file__).parent / 'fixtures/comparison_scope_pairs.json'
        for pair in json.loads(fixture.read_text(encoding='utf-8')):
            with self.subTest(pair=pair['name']):
                retained, restored, labels = [], [], []
                scope = ComparisonScope(('r0', 'r1'), ('c0', 'c1'))
                for rival in pair['rivals']:
                    sample = self.sample(rival)
                    sample['table'] = {'headers': pair['headers'],
                                       'rows': [['A', pair['target'], 'X'], ['B', rival, 'X']]}
                    full, arms = evidence_arms(sample, self.preparation(project=True), scope)
                    retained.append(arms['original'])
                    restored.append(arms['both'])
                    value, other = number(pair['target']), number(rival)
                    better = value < other if pair['order'] == 'min' else value > other
                    labels.append(better or (pair['ties_count'] and value == other))
                    self.assertEqual(check_scope(full, arms['original'], scope)['status'], 'insufficient_scope')
                    self.assertEqual(check_scope(full, arms['both'], scope)['status'], 'scope_covered')
                self.assertEqual(retained[0], retained[1])
                self.assertNotEqual(restored[0], restored[1])
                self.assertEqual(labels, pair['answers'])

    def test_subset_scope_does_not_restore_outside_rival(self):
        sample = self.sample('110')
        scope = ComparisonScope(('r0', 'r1'), ('c0', 'c1'))
        messages, audit = guarded_messages(sample, self.preparation(project=True), scope)
        self.assertEqual(audit['fallback'], 'restore_comparison_rows_and_columns')
        payload = json.loads(messages[1]['content'])
        self.assertEqual([row['row_id'] for row in payload['evidence']['rows']], ['r0', 'r1'])

    def test_full_evidence_passes_and_failed_preparation_recovers(self):
        sample = self.sample('110')
        scope = ComparisonScope(('r0', 'r1', 'r2'), ('c1',))
        _, audit = guarded_messages(sample, direct_preparation(sample), scope)
        self.assertEqual(audit['status'], 'scope_covered')
        messages, audit = guarded_messages(sample, {'status': 'failed'}, scope)
        self.assertEqual(audit['status'], 'insufficient_scope')
        self.assertEqual(len(json.loads(messages[1]['content'])['evidence']['rows']), 3)

    def test_bad_scope_and_changed_source_rejected(self):
        sample = self.sample('110')
        scope = ComparisonScope(('r0', 'r1'), ('c1',))
        full, arms = evidence_arms(sample, self.preparation(), scope)
        arms['both'][0]['fields'][1] = {**arms['both'][0]['fields'][1], 'value': '999'}
        self.assertIn({'row_id': 'r0', 'column': 'c1'},
                      check_scope(full, arms['both'], scope)['missing_cells'])
        with self.assertRaises(ValueError):
            check_scope(full, arms['both'], ComparisonScope(('r99',), ('c1',)))
