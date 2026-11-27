"""统计必须保留失败、按表采样，未知成本不能补零；不测试模型能力。"""
from copy import deepcopy
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from scripts.report_execution_receipt import compare, aggregate_qa, replay_preserving_archive
from tableqa.data import example


class ReceiptStatisticsTests(unittest.TestCase):
    def fixtures(self):
        a = example('tabfact', 'validation', 'a', 'shared', ['Value'], [['1']], 'Synthetic A', 1)
        b = deepcopy(a);b['id'] = 'b';b['question'] = 'Synthetic B'
        cost = dict(model_calls=1, repairs=0, input_tokens=8, output_tokens=4,
                    model_seconds=.1, total_seconds=.2, input_context_overflow=0, output_limit_hits=0)
        rows = [{'dataset': 'tabfact', 'id': uid, 'status': 'ok', 'answer': 1,
                 'metrics': {'qa': deepcopy(cost)}} for uid in ('a', 'b')]
        return [a, b], rows

    def test_failure_stays_in_denominator_and_same_table_questions_stay_together(self):
        samples, baseline = self.fixtures()
        candidate = deepcopy(baseline)
        candidate[1].update(status='failed', answer=None)
        result = compare(samples, baseline, candidate, [1, 1], [1, 0])
        self.assertEqual(result['paired']['b'], .5)
        self.assertEqual(result['paired']['n_questions'], 2)
        self.assertEqual(result['paired']['n_tables'], 1)
        self.assertEqual(result['paired']['ci95'], [-.5, -.5])
        self.assertEqual(result['counts']['regressed'], 1)
        self.assertEqual(result['counts']['candidate_failed'], 1)
        self.assertFalse(result['automatic_adoption'])

    def test_failed_output_cannot_receive_a_correct_score(self):
        samples, baseline = self.fixtures()
        candidate = deepcopy(baseline);candidate[0]['status'] = 'failed'
        with self.assertRaisesRegex(ValueError, 'Failed candidate received credit'):
            compare(samples, baseline, candidate, [1, 1], [1, 1])

    def test_unknown_token_cost_remains_unknown(self):
        _, rows = self.fixtures();rows[0]['metrics']['qa']['input_tokens'] = None
        cost = aggregate_qa(rows)
        self.assertIsNone(cost['input_tokens'])
        self.assertEqual(cost['model_calls'], 2)
        self.assertEqual(cost['output_tokens'], 8)

    def test_changed_answer_does_not_mean_improved_accuracy(self):
        samples, baseline = self.fixtures()
        candidate = deepcopy(baseline);candidate[0]['answer'] = 0
        result = compare(samples, baseline, candidate, [0, 1], [0, 1])
        self.assertEqual(result['counts']['answer_changed'], 1)
        self.assertEqual(result['counts']['corrected'], 0)
        self.assertFalse(result['primary_point_estimate_improved'])

    def test_reordered_records_are_rejected_instead_of_silently_paired(self):
        samples, baseline = self.fixtures()
        with self.assertRaisesRegex(ValueError, 'order/identity'):
            compare(samples, baseline, list(reversed(baseline)), [1, 1], [1, 1])

    def test_local_replay_does_not_change_downloaded_linux_report_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp);path = root/'independent-replay.json'
            original = b'{"server": true}\n';path.write_bytes(original)
            def regenerated(*args):
                path.write_bytes(b'{"local": true}\r\n')
            with patch('scripts.report_execution_receipt.verify', side_effect=regenerated):
                local = replay_preserving_archive(root, None)
            self.assertEqual(local, {'local': True})
            self.assertEqual(path.read_bytes(), original)

    def test_local_replay_failure_also_restores_downloaded_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp);path = root/'independent-replay.json'
            original = b'{"server": true}\n';path.write_bytes(original)
            def failed(*args):
                path.write_bytes(b'partial local report')
                raise ValueError('Replay failed')
            with patch('scripts.report_execution_receipt.verify', side_effect=failed):
                with self.assertRaisesRegex(ValueError, 'Replay failed'):
                    replay_preserving_archive(root, None)
            self.assertEqual(path.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
