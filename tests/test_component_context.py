"""计算结果的原始行上下文只来自最终来源，不恢复已排除分组或参考标注。"""
from copy import deepcopy
import json
import unittest

from tableqa import r2_policy_messages as candidate, r2_messages
from tableqa.component_runtime import predict_component_candidate
from tableqa.models import ReplayModel


def sample():
    return {'id': 'context-fixture', 'dataset': 'fetaqa', 'task': 'freeform',
            'question': 'What are A’s years and record?',
            'table': {'headers': ['Team', 'Record', 'Year', 'Note'],
                      'rows': [['A', '8–3', '2001', None], ['A', '11–4', '2002', ''], ['B', '2–2', '2003', 0]]}}


def plan():
    return [{'op': 'Groupby_or_sortby_column', 'mode': 'groupby', 'by': ['c0'], 'aggregations': [
        {'fn': 'sum', 'column': 'c1', 'as': label, 'component': {
            'delimiter': '–', 'allowed_parts': [2], 'index': i, 'label': label}}
        for i, label in enumerate(['wins', 'losses'])]},
        {'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'A'},
        {'op': 'Generate_key_rows_abstract'}]


class ComponentContextTests(unittest.TestCase):
    def test_final_lineage_excludes_later_filtered_groups_and_preserves_years(self):
        source = sample()
        before = deepcopy(source)
        messages, _ = candidate.qa_messages(source, plan(), 'source_rows')
        payload = json.loads(messages[1]['content'])
        self.assertEqual(payload['evidence']['rows'][0]['values'], ['A', 19, 7])
        context = payload['source_context']
        self.assertEqual(context['by_result_row'], {'g0': ['r0', 'r1']})
        self.assertEqual([r['row_id'] for r in context['evidence']['rows']], ['r0', 'r1'])
        self.assertEqual([r['values'][2] for r in context['evidence']['rows']], ['2001', '2002'])
        self.assertEqual(context['evidence']['rows'][0]['values'][3], None)
        self.assertEqual(context['evidence']['rows'][1]['values'][3], '')
        self.assertEqual(source, before)

    def test_empty_final_group_does_not_fallback_to_any_original_row(self):
        operations = plan()
        operations[1]['value'] = 'not present'
        messages, _ = candidate.qa_messages(sample(), operations, 'source_rows')
        payload = json.loads(messages[1]['content'])
        self.assertTrue(payload['empty_result'])
        self.assertEqual(payload['source_context']['evidence']['rows'], [])
        self.assertEqual(payload['source_context']['by_result_row'], {})

    def test_hidden_fields_never_change_either_evidence_view(self):
        source = sample()
        dirty = deepcopy(source)
        dirty.update(reference='SECRET_ANSWER', highlighted_cells=[[2, 2]], source_context='FORGED_CACHE')
        for view in ['result_only', 'source_rows']:
            self.assertEqual(candidate.plan_messages(source, view), candidate.plan_messages(dirty, view))
            self.assertEqual(candidate.qa_messages(source, plan(), view), candidate.qa_messages(dirty, plan(), view))

    def test_views_have_distinct_identity_but_same_planner_and_results(self):
        a, trace_a = candidate.qa_messages(sample(), plan(), 'result_only')
        b, trace_b = candidate.qa_messages(sample(), plan(), 'source_rows')
        self.assertEqual(trace_a, trace_b)
        self.assertEqual(candidate.plan_messages(sample()), candidate.plan_messages(sample(), 'source_rows'))
        self.assertNotEqual(candidate.method_spec()['method_hash'], candidate.method_spec('source_rows')['method_hash'])
        pa, pb = json.loads(a[1]['content']), json.loads(b[1]['content'])
        pb.pop('source_context')
        self.assertEqual(pa, pb)
        self.assertTrue(b[0]['content'].startswith(a[0]['content']))
        self.assertIn('do not add raw rows to computed totals again', b[0]['content'])

    def test_noncomponent_qa_remains_exact_r2(self):
        operations = [{'op': 'Generate_key_rows_abstract'}]
        for view in ['result_only', 'source_rows']:
            self.assertEqual(candidate.qa_messages(sample(), operations, view), r2_messages.qa_messages(sample(), operations))

    def test_context_overflow_is_a_failure_not_silent_truncation(self):
        class Oversized:
            def apply_chat_template(self, *args, **kwargs):
                return range(3585)
        result = predict_component_candidate(sample(), ReplayModel([{'operations': plan()}]), ReplayModel([]),
                    tokenizers={'qa': Oversized()}, plan_variant='r2_policy_context')
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['failure']['type'], 'ContextLimitError')
        self.assertEqual(result['metrics']['phase_calls'], {'plan': 1})
        self.assertIsNone(result['answer'])
        self.assertFalse(result['training_approved'])


if __name__ == '__main__':
    unittest.main()
