"""结果验收不得漏掉失败、冒充正确率或泄露私有方法映射。"""
import json
import hashlib
from pathlib import Path
import tempfile
import unittest

from scripts.analyze_r2_mixed_pilot import build, frozen_inputs
from tableqa.data import digest


def fixture(failed=False, synthetic=False):
    sources = [{'public_sample': {'id': f'PRIVATE_SOURCE_{i}', 'question': 'What is the value?',
                'title': 'Example', 'table': {'headers': ['Value'], 'rows': [['7']]},
                'reference': 'PRIVATE_REFERENCE'}, 'source_sample_hash': f'source-{i}'} for i in range(20)]
    rows, proposals, reports = [], [], []
    for arm in ('r2_compatible', 'r2_mixed'):
        current = []
        for i, s in enumerate(sources):
            is_failed = failed and arm == 'r2_mixed' and i == 0
            current.append({'id': s['public_sample']['id'], 'sample_hash': digest(s['public_sample']),
                'original_train_source_hash': s['source_sample_hash'], 'plan_variant': arm,
                'method': {'name': 'PRIVATE_'+arm}, 'feedback_version': 'v2', 'training_approved': False,
                'status': 'failed' if is_failed else 'ok', 'answer': None if is_failed else arm+' seven.',
                'failure': {'type': 'ExecutionError', 'message': 'invalid plan'} if is_failed else None,
                'execution_trace': [] if is_failed else [{'after': {'abstracts_ready': True}}],
                'generation_trace': [] if is_failed else [{'phase': 'qa',
                    'messages': [{'content': 'system'}, {'content': json.dumps({'evidence': {'rows': []}})}],
                    'response': {'backend': 'CPU-fixture' if synthetic and arm == 'r2_mixed' else 'unit-fixture'}}],
                'metrics': {'model_calls': 0 if is_failed else 1, 'repairs': 0, 'input_tokens': None,
                            'output_tokens': None, 'model_seconds': 1.}})
        proposal = {'plan_variant': arm, 'method': {'name': 'PRIVATE_'+arm}, 'feedback_version': 'v2',
                    'samples_hash': digest(sources)}
        if rows:
            proposal['comparison_baseline'] = {'proposal_hash': proposals[0]['proposal_hash'],
                                               'record_hashes': [digest(r) for r in rows[0]]}
        proposal['proposal_hash'] = digest(proposal)
        replay = {'complete_replay': True, 'questions': 20, 'proposal_hash': proposal['proposal_hash'],
                  'record_hashes': [digest(r) for r in current]}
        rows.append(current)
        proposals.append(proposal)
        reports.append(replay)
    return sources, rows[0], rows[1], proposals[0], proposals[1], reports[0], reports[1]


class MixedAnalysisTests(unittest.TestCase):
    def test_changed_answers_are_not_accuracy_and_unknown_cost_stays_unknown(self):
        report, cases, labels, private = build(*fixture())
        self.assertEqual(report['both_complete_answer_text_changes'], 20)
        self.assertFalse(report['accuracy_improvement_proven'])
        self.assertIsNone(report['arms']['r2_mixed']['answer_accuracy'])
        self.assertIsNone(report['arms']['r2_mixed']['costs']['input_tokens'])
        self.assertEqual(report['human_review_complete'], 0)

    def test_failed_question_stays_in_review_and_raw_hashes_are_preserved(self):
        data = fixture(failed=True)
        report, cases, labels, private = build(*data)
        self.assertEqual(len(cases), 20)
        self.assertEqual(report['qa_completion_transitions']['control_only_qa_complete'], 1)
        self.assertEqual(sum(c[n]['answer'] is None for c in cases for n in ('A', 'B')), 1)
        actual = {digest(r) for rows in data[1:3] for r in rows}
        self.assertTrue(all(m[n]['record_hash'] in actual for m in private for n in ('A', 'B')))
        self.assertNotIn('PRIVATE_', json.dumps([cases, labels]))
        self.assertTrue(all(not l['review_complete'] and l['human_reviewer'] is None for l in labels))
        self.assertTrue(all(l[n]['missing_zero_semantics_supported'] is None for l in labels for n in ('A', 'B')))

    def test_records_changed_after_replay_are_rejected(self):
        data = list(fixture())
        data[2][0]['answer'] = 'changed after replay'
        with self.assertRaisesRegex(ValueError, 'Records changed after replay'):
            build(*data)

    def test_dropped_failed_question_is_rejected(self):
        data = list(fixture(failed=True))
        data[2] = data[2][1:]
        with self.assertRaisesRegex(ValueError, 'All20questions'):
            build(*data)

    def test_synthetic_preview_never_produces_human_review_cases(self):
        data = fixture(synthetic=True)
        report, cases, labels, private = build(*data, synthetic=True)
        self.assertIsNone(cases)
        self.assertIsNone(labels)
        self.assertIsNone(private)
        self.assertEqual(report['scope'], 'CPU synthetic preview only')
        with self.assertRaisesRegex(ValueError, 'Synthetic answers'):
            build(*data)

    def test_changed_frozen_bytes_reject_before_result_analysis(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/'input.py').write_text('original', encoding='utf-8')
            manifest = {'input.py': hashlib.sha256(b'original').hexdigest()}
            (root/'input-manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
            (root/'freeze.json').write_text(json.dumps({'input_manifest_hash': digest(manifest)}), encoding='utf-8')
            frozen_inputs(root)
            (root/'input.py').write_text('changed', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Frozen input changed'):
                frozen_inputs(root)


if __name__ == '__main__':
    unittest.main()
