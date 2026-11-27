"""待审线索不得冒充语义错误，也不得把累计来源当成QA实际行。"""
import json
import unittest
from scripts.audit_fetaqa_computation_requests import inspect_public


class ComputationReviewTests(unittest.TestCase):
    def test_stored_total_is_review_only_and_actual_evidence_is_preserved(self):
        evidence = {'format':'table','rows':[{'row_id':'r2','values':[27]}]}
        pred = {'initial_messages':[{'content':'system'}, {'content':json.dumps({'evidence':evidence})}],
                'status':'ok','answer':'27'}
        prep = {'status':'prepared','operations':[{'op':'abstract'}], 'evidence':['r9:c0']}
        row = inspect_public('How many total wins?', prep, pred)
        self.assertEqual(row['actual_qa_evidence'], evidence)
        self.assertEqual(row['qa_row_count'], 1)
        self.assertIsNone(row['semantic_error'])
        self.assertIn('QUANTITY_WITHOUT_PROGRAM_AGGREGATE_REVIEW', row['flags'])

    def test_existing_aggregation_and_upstream_failure_not_called_missing_computation(self):
        pred = {'status':'failed', 'answer':None, 'initial_messages':[]}
        for prep in [{'status':'failed','operations':[]},
                     {'status':'prepared','operations':[{'op':'group_aggregate','by':[],
                        'aggregations':[{'fn':'count','as':'n'}]}]}]:
            row = inspect_public('How many wins and losses?', prep, pred)
            self.assertNotIn('QUANTITY_WITHOUT_PROGRAM_AGGREGATE_REVIEW', row['flags'])
            self.assertIsNone(row['semantic_error'])


if __name__ == '__main__':
    unittest.main()
