"""正确证据与旧QA失败分开审核，仍拒绝错误计划、标签泄漏和陈旧签认。"""
from copy import deepcopy
import json
import unittest

from scripts.run_accuracy_study import cfg
from tableqa.accuracy_repair import prepare, answer
from tableqa.accuracy_training import review_identity, validate_training_source
from tableqa.data import example
from tableqa.executed_qa_training import record, review_template, source_view, build_records
from tableqa.models import ReplayModel


class ExecutedQATrainingTests(unittest.TestCase):
    def source(self):
        sample = example('wikitq', 'train', 'four-seasons', 'fictional', ['Season', 'Wins'],
                         [['A', 11], ['B', 10], ['C', 11], ['D', 16]],
                         'How many seasons had at least ten wins?', ['4'])
        prep = prepare(sample, ReplayModel([{'operations': [
            {'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c1', 'cmp': 'ge', 'value': 10, 'type': 'number'},
            {'op': 'Generate_key_rows_abstract'}]}]), cfg(), 'R2')
        review = review_template(sample, prep)
        review.update(decision='accepted', checks={k: True for k in review['checks']},
                      reviewer_type='AI', reviewer_id='test-reviewer',
                      reason='All four shown seasons satisfy the threshold and official count4 is supported.')
        return sample, prep, review

    def test_wrong_old_qa_can_supply_correct_evidence_without_approving_chain(self):
        s, p, r = self.source()
        old = answer(s, p, ReplayModel([{'answer': ['2']}]), cfg(), 'R2')
        row = record(s, p, r)
        self.assertEqual(row['messages'], old['initial_messages'])
        self.assertEqual(json.loads(row['target']), {'answer': ['4']})
        self.assertFalse(row['teacher_chain_supervision'])
        self.assertFalse(row['teacher_chain_approved'])
        chain_review = {**review_identity(s, p, old), 'decision': 'accepted', 'conditions_checked': True}
        with self.assertRaisesRegex(ValueError, 'Official answer match'):
            validate_training_source(s, p, old, chain_review, official_score=0)

    def test_reference_never_changes_messages_but_invalidates_review(self):
        s, p, r = self.source(); changed = deepcopy(s); changed['reference'] = ['2']
        self.assertEqual(source_view(s, p)[0], source_view(changed, p)[0])
        with self.assertRaisesRegex(ValueError, 'binding differs'):
            record(changed, p, r)

    def test_missing_rejected_or_insufficient_review_cannot_export(self):
        s, p, r = self.source()
        for review in (None, review_template(s, p), {**r, 'decision': 'rejected'},
                       {**r, 'teacher_chain_approved': True},
                       {**r, 'checks': None},
                       {**r, 'checks': {**r['checks'], 'evidence_sufficient': False}}):
            with self.assertRaises(ValueError): record(s, p, review)

    def test_evaluation_sources_and_fetaqa_are_not_silently_accepted(self):
        s, p, r = self.source()
        for changed in ({**s, 'split': 'validation'}, {**s, 'split': 'test'}, {**s, 'dataset': 'fetaqa'}):
            with self.assertRaises(ValueError): record(changed, p, r)

    def test_forged_trace_or_public_chain_is_not_repaired_by_a_review(self):
        s, p, r = self.source()
        for field in ('trace', 'operation_chain'):
            changed = deepcopy(p); changed[field] = []
            with self.assertRaises(ValueError): record(s, changed, r)

    def test_review_requires_explicit_reviewer_type_and_reason(self):
        s, p, r = self.source()
        for field in ('reviewer_type', 'reviewer_id', 'reason'):
            changed = deepcopy(r); changed[field] = ''
            with self.assertRaises(ValueError): record(s, p, changed)

    def test_batch_requires_complete_review_and_preserves_failed_sources(self):
        s, p, r = self.source()
        failed_sample = {**s, 'id': 'failed-source'}
        failed_plan = {'dataset': 'wikitq', 'id': failed_sample['id'], 'status': 'failed'}
        with self.assertRaisesRegex(ValueError, 'review coverage'):
            build_records([s, failed_sample], [p, failed_plan], [])
        rows, outcomes = build_records([s, failed_sample], [p, failed_plan], [r])
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(outcomes), 2)
        self.assertEqual({v['decision'] for v in outcomes}, {'accepted_qa_only', 'upstream_failed'})
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            build_records([s, s], [p], [r])

    def test_review_rejection_is_counted_and_not_replaced_with_official_full_table(self):
        s, p, r = self.source();r['decision'] = 'rejected'
        rows, outcomes = build_records([s], [p], [r])
        self.assertEqual(rows, [])
        self.assertEqual(outcomes[0]['decision'], 'rejected')

    def test_filter_keeps_original_position_gaps_for_reviewed_consecutive_qa(self):
        # QA需要的连续性可编码在原始行ID里；不能重新编号为连续的r0/r1/r2。
        s = example('wikitq', 'train', 'film-gap', 'fictional-films', ['Year', 'Director'],
                    [[2000, 'D'], [2001, 'Other'], [2002, 'Other'], [2003, 'D'], [2004, 'D']],
                    'How many consecutive films were directed by D?', ['2'])
        p = prepare(s, ReplayModel([{'operations': [
            {'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c1', 'cmp': 'eq', 'value': 'D', 'type': 'text'},
            {'op': 'Groupby_or_sortby_column', 'mode': 'sortby', 'column': 'c0', 'type': 'number', 'descending': False},
            {'op': 'Generate_key_rows_abstract'}]}]), cfg(), 'R2')
        messages, target, _ = source_view(s, p)
        rows = json.loads(messages[1]['content'])['evidence']['rows']
        self.assertEqual([r['row_id'] for r in rows], ['r0', 'r3', 'r4'])
        self.assertEqual(json.loads(target), {'answer': ['2']})


if __name__ == '__main__': unittest.main()
