"""语义复核不是硬拒绝、额外修复或人工签认；全部保持实际程序执行。"""
from copy import deepcopy
import unittest

from scripts.run_accuracy_study import cfg
from tableqa.accuracy_repair import prepare
from tableqa.data import example
from tableqa.models import ReplayModel
from tableqa.semantic_plan_revision import revise, route, answer


class Tokenizer:
    def __init__(self, count=200): self.count = count
    def apply_chat_template(self, *args, **kwargs): return [0] * self.count


class NoCall:
    def generate(self, messages): raise AssertionError('Unexpected model call')


class SemanticPlanRevisionTests(unittest.TestCase):
    def source(self, repaired=False, failed=False, good=False):
        sample = example('wikitq', 'train', 'revision', 'fictional', ['City', 'Value'],
                         [['A', 4], ['B', 9]], 'Which has more Value, A or B?', ['B'])
        plan = {'operations': [{'op': 'Generate_key_rows_abstract'}] if good else [
            {'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'A'},
            {'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c0', 'cmp': 'eq', 'value': 'B'},
            {'op': 'Generate_key_rows_abstract'}]}
        responses = ['bad', 'bad'] if failed else ['bad', plan] if repaired else [plan]
        return sample, prepare(sample, ReplayModel(responses), cfg(), 'R2')

    def corrected(self):
        return {'operations': [
            {'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c0', 'cmp': 'in', 'value': ['A', 'B']},
            {'op': 'Generate_key_rows_abstract'}]}

    def test_replacement_runs_from_original_table_and_preserves_parent(self):
        s, p = self.source(); original = deepcopy(p)
        new = revise(s, p, ReplayModel([self.corrected()]), cfg(), Tokenizer())
        self.assertEqual(p, original)
        self.assertEqual(new['plan_revision']['decision'], 'revised')
        self.assertEqual(len(new['trace'][-1]['after']['rows']), 2)
        self.assertTrue(new['plan_revision']['qa_view_changed'])
        self.assertEqual(new['metrics']['repairs'], 1)
        self.assertEqual(new['metrics']['model_calls'], p['metrics']['model_calls'] + 1)
        self.assertEqual([e['phase'] for e in new['generation_trace']], ['plan', 'plan_revision'])
        self.assertEqual(new['semantic_verification'], 'not_proven')
        self.assertFalse(new['training_approved'])

    def test_revision_consumes_the_qa_retry_even_when_unchanged(self):
        s, p = self.source(good=True)
        new = revise(s, p, ReplayModel([{'operations': p['operation_chain']}]), cfg(), Tokenizer())
        self.assertEqual(new['plan_revision']['decision'], 'unchanged')
        qa = ReplayModel(['invalid', {'answer': ['B']}])
        result = answer(s, new, qa, cfg())
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(len(result['generation_trace']), 1)
        self.assertEqual(next(qa.responses), {'answer': ['B']})

    def test_invalid_revision_rolls_back_but_keeps_failure_and_cost(self):
        s, p = self.source(good=True)
        bad = {'operations': [{'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c99', 'cmp': 'eq', 'value': 'A'},
                              {'op': 'Generate_key_rows_abstract'}]}
        new = revise(s, p, ReplayModel([bad]), cfg(), Tokenizer())
        self.assertEqual(new['plan_revision']['decision'], 'review_failed_retain_original')
        self.assertIsNotNone(new['plan_revision']['failure'])
        self.assertEqual(new['operations'], p['operations'])
        self.assertEqual(new['trace'], p['trace'])
        self.assertEqual(new['metrics']['repairs'], 1)
        self.assertFalse(new['generation_trace'][-1]['accepted'])

    def test_original_failure_and_used_budget_skip_without_model_calls(self):
        for options, decision in [({'failed': True}, 'skip_original_failure'),
                                  ({'repaired': True}, 'skip_used_budget')]:
            s, p = self.source(**options); new = revise(s, p, NoCall(), cfg(), Tokenizer())
            self.assertEqual(new['plan_revision']['decision'], decision)
            self.assertEqual(new['metrics'], p['metrics'])
            self.assertEqual(new['status'], p['status'])

    def test_budget_overflow_retains_original_and_original_qa_retry(self):
        s, p = self.source(good=True)
        new = revise(s, p, NoCall(), cfg(), Tokenizer(3585))
        self.assertEqual(new['plan_revision']['decision'], 'skip_context')
        self.assertEqual(new['metrics']['repairs'], 0)
        result = answer(s, new, ReplayModel(['invalid', {'answer': ['B']}]), cfg())
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(len(result['generation_trace']), 2)

    def test_references_and_highlights_do_not_change_route_or_messages(self):
        s, p = self.source(); changed = deepcopy(s)
        changed.update(reference=['WRONG'], highlighted_cells=[[99, 99]], trajectory_review_approved=True)
        self.assertEqual(route(s, p, cfg(), Tokenizer()), route(changed, p, cfg(), Tokenizer()))

    def test_changed_source_or_repeated_review_cannot_reuse_parent(self):
        s, p = self.source()
        with self.assertRaises(ValueError): route({**s, 'question': 'A different question'}, p, cfg(), Tokenizer())
        changed = deepcopy(s); changed['table']['rows'][0][1] = 40
        with self.assertRaises(ValueError): route(changed, p, cfg(), Tokenizer())
        new = revise(s, p, ReplayModel([self.corrected()]), cfg(), Tokenizer())
        with self.assertRaises(ValueError): revise(s, new, NoCall(), cfg(), Tokenizer())

    def test_backend_failure_preserves_replayable_error_type_and_unknown_tokens(self):
        class Failed:
            def generate(self, messages): raise RuntimeError('backend unavailable')
        s, p = self.source(good=True); new = revise(s, p, Failed(), cfg(), Tokenizer())
        self.assertEqual(new['plan_revision']['decision'], 'review_failed_retain_original')
        self.assertTrue(new['generation_trace'][-1]['error'].startswith('RuntimeError:'))
        self.assertIsNone(new['metrics']['input_tokens'])
        self.assertEqual(new['metrics']['repairs'], 1)

    def test_extra_answer_and_fifth_operation_are_not_accepted(self):
        s, p = self.source(good=True)
        for proposal in ({**self.corrected(), 'answer': ['B']}, {'operations': [{'op': 'derive'}]}):
            new = revise(s, p, ReplayModel([proposal]), cfg(), Tokenizer())
            self.assertEqual(new['plan_revision']['decision'], 'review_failed_retain_original')
            self.assertEqual(new['operations'], p['operations'])


if __name__ == '__main__': unittest.main()
