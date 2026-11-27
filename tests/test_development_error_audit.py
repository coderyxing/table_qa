"""离线归因必须保留失败、严格绑定来源，并避免把自由文本差异当错误率。"""
from copy import deepcopy
import unittest

from scripts.audit_development_errors import exact_index, observation, summarize
from tableqa.data import digest


class DevelopmentErrorAuditTests(unittest.TestCase):
    def fixture(self, dataset='tabfact'):
        sample = {'dataset': dataset, 'id': 'one', 'table_id': 't', 'split': 'validation',
                  'question': 'A?', 'reference': 1, 'table': {'headers': ['x'], 'rows': [['A']]}}
        prep = {'dataset': dataset, 'id': 'one', 'status': 'failed', 'operations': [],
                'failure': {'type': 'ContextLimitError', 'message': 'over budget'}}
        prediction = {'dataset': dataset, 'id': 'one', 'status': 'failed', 'answer': None,
                      'failure': {'type': 'ExecutionError', 'message': 'Common preparation did not finish'},
                      'common_preparation_hash': digest(prep), 'initial_messages': None}
        return sample, prep, prediction

    def test_upstream_failure_not_misattributed_to_qa_or_lost(self):
        row = observation(*self.fixture(), score=0)
        self.assertEqual(row['stage'], 'preparation_failure')
        self.assertIsNone(row['qa_failure'])
        self.assertEqual(row['preparation_failure_category'], 'context_limit')
        self.assertEqual(summarize([row])['n'], 1)
        self.assertNotIn('empty_final_evidence', row['flags'])

    def test_empty_success_is_observation_not_automatic_semantic_error(self):
        s, prep, p = self.fixture()
        prep.update(status='prepared', failure=None)
        p.update(status='ok', answer=1, failure=None, common_preparation_hash=digest(prep),
                 initial_messages=[{'role': 'system', 'content': 'x'},
                                   {'role': 'user', 'content': '{"evidence":{"rows":[]}}'}])
        r = observation(s, prep, p, 1)
        self.assertEqual(r['outcome'], 'correct')
        self.assertIn('empty_final_evidence', r['flags'])
        self.assertEqual(r['semantic_primary'], 'pending_review')

    def test_reference_and_variant_hash_tampering_fail_closed(self):
        s, prep, p = self.fixture()
        p['common_preparation_hash'] = 'different'
        with self.assertRaisesRegex(ValueError, 'binding'):
            observation(s, prep, p, 0)
        for split in ['train', 'test']:
            bad = deepcopy(s); bad['split'] = split
            with self.assertRaisesRegex(ValueError, 'development'):
                observation(bad, prep, p, 0)

    def test_incomplete_or_duplicate_predictions_cannot_change_denominator(self):
        row = {'dataset': 'wikitq', 'id': 'one'}
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            exact_index([row, row], 'wikitq', ['one'])
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            exact_index([row], 'wikitq', ['one', 'two'])

    def test_fetaqa_has_no_fabricated_binary_error_count(self):
        r = observation(*self.fixture('fetaqa'), score=None)
        self.assertEqual(r['outcome'], 'freeform_unreviewed')
        self.assertIsNone(summarize([r])['completed_incorrect'])


if __name__ == '__main__':
    unittest.main()
