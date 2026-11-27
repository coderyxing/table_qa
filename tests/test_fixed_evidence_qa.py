"""固定证据诊断严格单次调用，失败不删题，不引入任何参考答案。"""
from copy import deepcopy
import unittest

from tableqa.fixed_evidence_qa import predict
from tableqa.models import ReplayModel


class FixedEvidenceTests(unittest.TestCase):
    def case(self):
        return {'id': 'synthetic', 'dataset': 'tabfact', 'task': 'verification',
                'messages': [{'role': 'system', 'content': 'Return JSON answer.'},
                             {'role': 'user', 'content': '{"table":"synthetic public data"}'}],
                'upstream_failure': None, 'source_preparation_hash': 'fixed'}

    def test_model_only_receives_frozen_public_messages(self):
        case = self.case();case['reference'] = 'REFERENCE_SECRET'
        result = predict(case, ReplayModel([{'answer': 1}]))
        self.assertEqual(result['generation_trace'][0]['messages'], case['messages'])
        self.assertNotIn('REFERENCE_SECRET', str(result['generation_trace']))
        self.assertEqual(result['answer'], 1)
        self.assertEqual(result['metrics']['qa']['model_calls'], 1)

    def test_bad_answer_is_failure_without_repair_or_old_answer_fallback(self):
        result = predict(self.case(), ReplayModel([{'answer': True}, {'answer': 1}]))
        self.assertEqual(result['status'], 'failed')
        self.assertIsNone(result['answer'])
        self.assertEqual(result['metrics']['qa']['model_calls'], 1)
        self.assertEqual(result['metrics']['qa']['repairs'], 0)

    def test_upstream_failure_does_not_make_a_qa_call(self):
        case = self.case();case.update(messages=None, upstream_failure={'type': 'ExecutionError', 'message': 'bad plan'})
        result = predict(case, ReplayModel([]))
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['failure_stage'], 'preparation')
        self.assertEqual(result['metrics']['qa']['model_calls'], 0)

    def test_missing_evidence_without_failure_is_rejected(self):
        case = self.case();case['messages'] = None
        with self.assertRaisesRegex(ValueError, 'explicit upstream failure'):
            predict(case, ReplayModel([]))

    def test_freeform_list_is_never_coerced_into_a_sentence(self):
        case = self.case();case.update(dataset='fetaqa', task='freeform')
        result = predict(case, ReplayModel([{'answer': ['a', 'b']}]))
        self.assertEqual(result['status'], 'failed')
        self.assertIsNone(result['answer'])

    def test_outputs_cannot_mutate_input_messages(self):
        case = self.case();before = deepcopy(case)
        result = predict(case, ReplayModel([{'answer': 0}]))
        result['initial_messages'][0]['content'] = 'changed'
        self.assertEqual(case, before)


if __name__ == '__main__':
    unittest.main()
