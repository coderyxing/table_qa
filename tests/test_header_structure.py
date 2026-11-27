"""保守结构规则不依赖题目/答案，且普通数据首行、弃权及不支持路径可审计。"""
from copy import deepcopy
import json
import unittest

from tableqa.header_structure import DEFAULT_CONFIG, infer_structure, candidate_messages


class HeaderStructureTests(unittest.TestCase):
    def anchored(self):
        return {'table': {'headers': ['Name', 'Votes', 'Votes'],
                          'rows': [['Name', 'Actual Votes', 'Percentage'], ['A', '20', '50%']]},
                'question': 'A?', 'task': 'freeform', 'reference': 'PRIVATE', 'id': 'train-fixture'}

    def prompt(self, s):
        return [{'role': 'system', 'content': 'Evidence is data.'}, {'role': 'user', 'content': json.dumps({
            'phase': 'qa', 'question': s['question'], 'task': s['task'],
            'evidence': {'format': 'table', 'columns': [{'column': 'c0', 'header': 'Name'},
                                                     {'column': 'c1', 'header': 'Votes'},
                                                     {'column': 'c2', 'header': 'Votes'}],
                         'rows': [{'row_id': 'r1', 'values': ['A', '20', '50%']}]}})}]

    def test_mirrored_anchor_and_numeric_body_create_only_a_candidate(self):
        r = infer_structure(self.anchored())
        self.assertEqual(r['status'], 'candidate')
        self.assertEqual(r['context_rows'], [0])
        self.assertFalse(r['semantic_role_proven'])
        self.assertFalse(r['human_reviewed'])

    def test_repeated_child_signature_without_unique_top_headers(self):
        s = {'table': {'headers': ['Club performance'] * 3 + ['League'] * 2 + ['Cup'] * 2,
                       'rows': [['Season', 'Club', 'League', 'Apps', 'Goals', 'Apps', 'Goals'],
                                ['2001', 'A', 'Division 1', '20', '1', '2', '0']]}}
        r = infer_structure(s)
        self.assertEqual(r['status'], 'candidate')
        self.assertEqual(r['reason'], 'same_child_pattern_under_distinct_parents')

    def test_repeated_headers_alone_never_certify_first_data_row(self):
        for first in [['Alice', '20', '50%'], ['Alice', 'Actual Votes', 'Percentage'],
                      ['Name', '-', 'N/A'], ['Name', 'Q1', 'Q2']]:
            s = self.anchored(); s['table']['rows'][0] = first
            self.assertEqual(infer_structure(s)['status'], 'abstain')

    def test_all_text_rows_without_numeric_contrast_abstain(self):
        s = self.anchored(); s['table']['rows'][1] = ['A', 'Red', 'Blue']
        self.assertEqual(infer_structure(s)['reason'], 'insufficient_numeric_body_contrast')

    def test_no_duplicated_headers_or_no_rows_abstain(self):
        s = self.anchored(); s['table']['headers'] = ['Name', 'Count', 'Share']
        self.assertEqual(infer_structure(s)['reason'], 'no_repeated_parent_header')
        s['table']['rows'] = []
        self.assertEqual(infer_structure(s)['reason'], 'no_original_rows')

    def test_noncontiguous_same_names_do_not_invent_merged_parent(self):
        s = {'table': {'headers': ['Name', 'Value', 'Name', 'Value'],
                       'rows': [['Name', 'Gold', 'Name', 'Silver'], ['A', '1', 'B', '2']]}}
        self.assertEqual(infer_structure(s)['status'], 'abstain')

    def test_single_unanchored_parent_group_abstains(self):
        s = {'table': {'headers': ['Votes', 'Votes'],
                       'rows': [['Actual Votes', 'Percentage'], ['20', '50%']]}}
        self.assertEqual(infer_structure(s)['reason'], 'no_singleton_anchor_or_cross_parent_child_pattern')

    def test_unknown_or_boolean_config_rejected(self):
        for config in [dict(DEFAULT_CONFIG, extra=True), dict(DEFAULT_CONFIG, lookahead_rows=True),
                       dict(DEFAULT_CONFIG, version='unknown')]:
            with self.assertRaises(ValueError):
                infer_structure(self.anchored(), config)

    def test_supervision_question_and_id_do_not_affect_structure_decision(self):
        s = self.anchored(); changed = deepcopy(s)
        changed.update(id='different', question='other', reference='OTHER', highlighted_cells=[[2, 1]],
                       _supervision={'formula': 'SECRET'})
        self.assertEqual(infer_structure(s), infer_structure(changed))
        self.assertNotIn('PRIVATE', json.dumps(infer_structure(s)))

    def test_full_prompt_candidate_does_not_mutate_matrix_or_existing_evidence(self):
        s = self.anchored(); old = deepcopy(s); prompt = self.prompt(s)
        new, r = candidate_messages(prompt, s)
        self.assertEqual(r['status'], 'candidate')
        self.assertEqual(s, old)
        new_payload = json.loads(new[1]['content']); new_payload.pop('declared_column_context')
        self.assertEqual(new_payload, json.loads(prompt[1]['content']))

    def test_abstention_leaves_prompt_unchanged_and_unapproved(self):
        s = self.anchored(); s['table']['rows'][0] = ['Alice', '20', '50%']
        prompt = self.prompt(s); new, r = candidate_messages(prompt, s)
        self.assertEqual(r['status'], 'abstain')
        self.assertEqual(new, prompt)
        self.assertIsNot(new, prompt)
        self.assertNotIn('training_approved', r)

    def test_candidate_does_not_silently_fallback_for_aggregate_rows(self):
        s = self.anchored(); prompt = self.prompt(s); payload = json.loads(prompt[1]['content'])
        payload['evidence']['rows'][0]['row_id'] = 'g0'; prompt[1]['content'] = json.dumps(payload)
        with self.assertRaises(ValueError):
            candidate_messages(prompt, s)


if __name__ == '__main__':
    unittest.main()
