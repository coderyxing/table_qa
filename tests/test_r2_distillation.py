"""当前R2训练目标必须能经真实推理入口编译，提示及审核不能沿用旧协议。"""
from copy import deepcopy
import json
import unittest

from tableqa.accuracy_repair import prepare, answer, official_qa_record
from tableqa.accuracy_training import review_identity
from tableqa.data import example
from tableqa.models import ReplayModel
from tableqa.r2_distillation import records
from tableqa.training import prepare_training_data
from scripts.run_accuracy_study import cfg


class R2DistillationTests(unittest.TestCase):
    def source(self, repaired=False):
        sample = example('wikitq', 'train', 'r2-train', 'table', ['City', 'Count'],
                         [['North', '7']], 'Which city?', ['North'])
        plan = {'operations': [{'op': 'Delete_unrelated_column', 'keep_columns': ['c0']},
                               {'op': 'Generate_key_rows_abstract'}]}
        responses = ['{}', plan] if repaired else [plan]
        prep = prepare(sample, ReplayModel(responses), cfg(), 'R2')
        pred = answer(sample, prep, ReplayModel([{'answer': ['North']}]), cfg(), 'R2')
        review = {**review_identity(sample, prep, pred), 'decision': 'accepted', 'conditions_checked': True}
        return sample, prep, pred, review

    def test_r2_plan_and_qa_training_prompts_match_actual_r2_inference(self):
        s, p, q, r = self.source()
        rows = records(s, p, q, r, cfg(), 'S1', 1)
        self.assertEqual(rows[0]['messages'], p['generation_trace'][0]['messages'])
        self.assertEqual(rows[1]['messages'], q['initial_messages'])
        self.assertEqual(json.loads(rows[0]['target'])['operations'][0]['op'], 'Delete_unrelated_column')
        self.assertEqual(len({v['training_method_hash'] for v in rows}), 1)

    def test_corrected_chain_is_recompiled_to_clean_initial_input(self):
        s, p, q, r = self.source(repaired=True)
        rows = records(s, p, q, r, cfg(), 'S1', 1)
        self.assertNotIn('repair_feedback', json.loads(rows[0]['messages'][1]['content']))
        compiled = prepare(s, ReplayModel([json.loads(rows[0]['target'])]), cfg(), 'R2')
        self.assertEqual(compiled['status'], 'prepared')
        self.assertEqual(compiled['operations'], p['operations'])

    def test_s0_uses_same_source_full_table_and_official_answer(self):
        s, p, q, r = self.source()
        row = records(s, p, q, r, cfg(), 'S0', 1)[0]
        expected = official_qa_record(s, cfg())
        self.assertEqual(row['messages'], expected['messages'])
        self.assertEqual(row['target'], expected['target'])
        self.assertFalse(row['teacher_chain_supervision'])

    def test_missing_review_and_evaluation_sources_cannot_enter_s1(self):
        s, p, q, r = self.source()
        with self.assertRaises(ValueError):records(s, p, q, None, cfg(), 'S1', 1)
        s = deepcopy(s);s['split'] = 'validation'
        with self.assertRaises(ValueError):records(s, p, q, r, cfg(), 'S1', 1)

    def test_old_qa_prompt_or_method_cannot_be_relabelled_as_r2(self):
        s, p, q, r = self.source()
        wrong = deepcopy(q);wrong['method_hash'] = 'old-ab-identity'
        with self.assertRaises(ValueError):records(s, p, wrong, r, cfg(), 'S1', 1)
        changed = deepcopy(q);changed['initial_messages'][0]['content'] += '\nDifferent QA protocol'
        fresh_review = {**review_identity(s, p, changed), 'decision': 'accepted', 'conditions_checked': True}
        with self.assertRaisesRegex(ValueError, 'QA prompt differ'):
            records(s, p, changed, fresh_review, cfg(), 'S1', 1)

    def test_s2_keeps_abstraction_boundary_and_identical_qa(self):
        s, _, _, _ = self.source()
        plan = {'operations': [
            {'op': 'Delete_unrelated_column', 'keep_columns': ['c0', 'c1']},
            {'op': 'Delete_unrelated_column', 'keep_columns': ['c0']},
            {'op': 'Generate_key_rows_abstract'}]}
        p = prepare(s, ReplayModel([plan]), cfg(), 'R2')
        q = answer(s, p, ReplayModel([{'answer': ['North']}]), cfg(), 'R2')
        r = {**review_identity(s, p, q), 'decision': 'accepted', 'conditions_checked': True}
        full = records(s, p, q, r, cfg(), 'S1', 1)
        short = records(s, p, q, r, cfg(), 'S2', 1)
        operations = json.loads(short[0]['target'])['operations']
        self.assertLess(len(operations), len(plan['operations']))
        self.assertEqual(operations[-1]['op'], 'Generate_key_rows_abstract')
        self.assertEqual(full[1]['messages'], short[1]['messages'])
        self.assertNotEqual(full[0]['training_method_hash'], short[0]['training_method_hash'])

    def test_training_guard_still_rejects_missing_or_different_method(self):
        s, p, q, r = self.source();rows = records(s, p, q, r, cfg(), 'S1', 1)
        with self.assertRaises(ValueError):prepare_training_data({}, rows, None)
        with self.assertRaises(ValueError):prepare_training_data({'training_method_hash': 'wrong'}, rows, None)

    def test_forged_execution_trace_is_not_trusted_even_with_a_fresh_review(self):
        from tableqa.data import digest
        s, p, q, _ = self.source();p = deepcopy(p);q = deepcopy(q)
        p['trace'][0]['after']['rows'] = []
        q['common_preparation_hash'] = digest(p)
        r = {**review_identity(s, p, q), 'decision': 'accepted', 'conditions_checked': True}
        with self.assertRaisesRegex(ValueError, 'actual execution'):
            records(s, p, q, r, cfg(), 'S1', 1)

    def test_fetaqa_still_requires_two_independent_humans(self):
        s = example('fetaqa', 'train', 'freeform', 't', ['City'], [['North']], 'Which city?', 'North')
        p = prepare(s, ReplayModel([{'operations': [{'op': 'Generate_key_rows_abstract'}]}]), cfg(), 'R2')
        q = answer(s, p, ReplayModel([{'answer': 'North'}]), cfg(), 'R2')
        r = {**review_identity(s, p, q), 'decision': 'accepted', 'conditions_checked': True,
             'reviewers': [{'id': x, 'type': 'AI', 'decision': 'accepted', 'independent': True} for x in ['a', 'b']]}
        with self.assertRaisesRegex(ValueError, 'human approvals'):
            records(s, p, q, r, cfg(), 'S1')


if __name__ == '__main__':
    unittest.main()
