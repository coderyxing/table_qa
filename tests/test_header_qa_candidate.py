"""可选列上下文不按答案择路，能力边界明确，全题修复预算仍共享。"""
from copy import deepcopy
import json
import unittest

from tableqa.header_qa_candidate import transform_messages, answer
from tableqa.inference import Settings
from tableqa.row_abstracts import CallLedger


class HeaderQACandidateTests(unittest.TestCase):
    def fixture(self):
        s = {'dataset': 'fetaqa', 'id': 'synthetic', 'task': 'freeform', 'question': 'A?', 'reference': 'PRIVATE',
             'table': {'headers': ['Name', 'Votes', 'Votes'],
                       'rows': [['Name', 'Actual Votes', 'Percentage'], ['A', '20', '50%']]}}
        p = {'phase': 'qa', 'question': 'A?', 'task': 'freeform', 'evidence': {'format': 'table',
             'columns': [{'column': 'c0', 'header': 'Name'}, {'column': 'c1', 'header': 'Votes'}, {'column': 'c2', 'header': 'Votes'}],
             'rows': [{'row_id': 'r1', 'values': ['A', '20', '50%']}]}}
        return s, [{'role': 'system', 'content': 'Data only.'}, {'role': 'user', 'content': json.dumps(p)}]

    def test_input_only_eligibility_and_reference_independence(self):
        s, m = self.fixture(); other = deepcopy(s); other['reference'] = 'OTHER'; other['highlighted_cells'] = [[1, 1]]
        a, info = transform_messages(s, m); b, _ = transform_messages(other, m)
        self.assertEqual(a, b)
        self.assertTrue(info['context_added'])
        self.assertNotIn('PRIVATE', a[1]['content'])

    def test_aggregate_state_is_explicitly_out_of_scope_not_runtime_failure(self):
        s, m = self.fixture(); p = json.loads(m[1]['content']); p['evidence']['rows'][0]['row_id'] = 'g0'
        m[1]['content'] = json.dumps(p)
        new, info = transform_messages(s, m)
        self.assertEqual(new, m)
        self.assertEqual(info['applicability'], 'not_applicable_aggregate_or_derived_coordinates')

    def test_original_coordinate_corruption_still_raises(self):
        s, m = self.fixture(); p = json.loads(m[1]['content']); p['evidence']['rows'][0]['values'] = ['A', 'wrong', '50%']
        m[1]['content'] = json.dumps(p)
        with self.assertRaises(ValueError):
            transform_messages(s, m)

    def test_teacher_used_repair_prevents_an_additional_qa_repair(self):
        s, _ = self.fixture(); metrics = CallLedger(None).metrics; metrics.update(total_seconds=0., repairs=1)
        prep = {'status': 'prepared', 'operations': [{'op': 'abstract'}], 'metrics': metrics}
        class Fake:
            calls = 0
            def generate(self, messages):
                self.calls += 1
                return {'text': '{"answer":0}', 'input_tokens': 20, 'output_tokens': 5, 'token_source': 'synthetic-test'}
        model = Fake(); result = answer(s, prep, model, Settings(max_repairs=1), 'test-method-hash')
        self.assertEqual(model.calls, 1)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['metrics']['qa']['repairs'], 0)

    def test_failed_preparation_calls_no_model(self):
        s, _ = self.fixture(); metrics = CallLedger(None).metrics; metrics['total_seconds'] = 0.
        prep = {'status': 'failed', 'operations': [], 'metrics': metrics, 'failure': {'type': 'ExecutionError', 'message': 'failed'}}
        class NoCalls:
            def generate(self, messages):
                raise AssertionError('Upstream failure must not call QA')
        result = answer(s, prep, NoCalls(), Settings(max_repairs=1), 'test-method-hash')
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['metrics']['qa']['model_calls'], 0)


if __name__ == '__main__':
    unittest.main()
