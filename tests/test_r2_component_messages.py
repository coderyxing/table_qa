"""完整R2加显式分量候选的CPU验收；不代表模型会选择这些参数。"""
from copy import deepcopy
import json
import unittest

from tableqa import r2_messages, r2_component_messages as candidate
from tableqa.component_runtime import predict_component_candidate
from tableqa.core import ExecutionError
from tableqa.models import ReplayModel
from tests.test_component_chain import chain
from tests.test_component_messages import sample


class R2ComponentMessageTests(unittest.TestCase):
    def test_inherits_entire_r2_payload_and_system_before_explicit_extension(self):
        old = r2_messages.plan_messages(sample())
        new = candidate.plan_messages(sample())
        self.assertEqual(new[1], old[1])
        self.assertEqual(new[0]['content'], old[0]['content'] + candidate.EXTENSION)
        state = json.loads(new[1]['content'])['state']
        self.assertEqual(state['columns'], ['c0', 'c1', 'c2'])
        self.assertEqual(state['row_ids'], ['r0', 'r1', 'r2'])
        self.assertIn('Repeated filters mean AND', new[0]['content'])
        self.assertIn('Never guess a numeric conversion', new[0]['content'])

    def test_scalar_qa_is_exactly_r2_and_control_still_rejects_components(self):
        plan = [{'op': 'Generate_key_rows_abstract'}]
        self.assertEqual(candidate.qa_messages(sample(), plan), r2_messages.qa_messages(sample(), plan))
        with self.assertRaises(ExecutionError):
            r2_messages.qa_messages(sample(), chain())
        self.assertNotEqual(candidate.method_spec()['method_hash'], r2_messages.method_spec()['method_hash'])

    def test_component_qa_contains_executed_totals_and_exact_source_declarations(self):
        source = sample()
        original = deepcopy(source)
        messages, trace = candidate.qa_messages(source, chain())
        evidence = json.loads(messages[1]['content'])
        self.assertEqual(messages[0], r2_messages.qa_messages(source, [{'op': 'Generate_key_rows_abstract'}])[0][0])
        self.assertEqual(evidence['evidence']['rows'][0]['values'], [19, 7])
        self.assertEqual(evidence['computations'][0]['input_row_ids'], ['r0', 'r1'])
        self.assertEqual(evidence['computations'][0]['component']['label'], 'wins')
        self.assertEqual(trace[2]['component_audit']['extractions'][0]['source_value'], '8–3')
        self.assertEqual(evidence['range_correctness'], 'not_proven')
        self.assertEqual(source, original)

    def test_hidden_reference_and_annotations_cannot_change_messages(self):
        source = sample()
        hidden = deepcopy(source)
        hidden.update(reference='SECRET_TARGET', highlighted_cells=[[99, 99]], human_labels={'correct': True})
        self.assertEqual(candidate.plan_messages(source), candidate.plan_messages(hidden))
        self.assertEqual(candidate.qa_messages(source, chain()), candidate.qa_messages(hidden, chain()))

    def test_mixed_arity_is_not_silently_padded_or_skipped(self):
        source = sample()
        source['table']['rows'][1][1] = '11–4–1'
        with self.assertRaisesRegex(ExecutionError, 'complete unsigned integer tuple'):
            candidate.qa_messages(source, chain())

    def test_runtime_executes_components_and_keeps_shared_repair_limit(self):
        result = predict_component_candidate(sample(), ReplayModel([{'operations': chain()}]),
                    ReplayModel([{'answer': []}, {'answer': 'Synthetic 19–7.'}]), plan_variant='r2_component')
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['method'], candidate.method_spec())
        self.assertEqual(result['metrics']['phase_calls'], {'plan': 1, 'qa': 2})
        self.assertEqual(result['metrics']['repairs'], 1)
        self.assertFalse(result['training_approved'])
        self.assertEqual(result['semantic_correctness'], 'not_proven')

    def test_candidate_keeps_fetaqa_scope(self):
        source = sample()
        source['dataset'] = 'other'
        with self.assertRaises(ValueError):
            candidate.qa_messages(source, chain())


if __name__ == '__main__':
    unittest.main()
