"""新契约的真实调用闭环、请求/执行双重审计及共享修复边界。"""
from copy import deepcopy
import json
import unittest

from scripts.run_accuracy_study import cfg
from tableqa.hitab_protected_pipeline import prepare, answer, first_messages
from tableqa.hitab_node_pipeline import answer as old_answer
from tableqa.models import ReplayModel, ContextLimitError
from tests.test_hitab_left_nodes import sample


class ProtectedPipelineTests(unittest.TestCase):
    def setUp(self):
        self.sample = sample()
        self.sample.update(id='synthetic', task='short', question='Female 65 to 74?', title='Synthetic')
        self.project = {'op': 'Delete_unrelated_column', 'keep_columns': ['c0', 'c1']}
        self.node = {'op': 'Select_key_rows', 'mode': 'left_nodes', 'node_cells': ['r4:c0', 'r5:c0']}
        self.first = {'operations': [self.project, self.node]}
        self.end = {'operations': [{'op': 'Generate_key_rows_abstract'}]}

    def test_full_model_request_compilation_execution_and_qa_replay(self):
        p = prepare(self.sample, ReplayModel([self.first, self.end]), cfg())
        self.assertEqual(p['status'], 'prepared')
        self.assertEqual(p['requested_operation_chain'][0]['keep_columns'], ['c0', 'c1'])
        self.assertEqual(p['operation_chain'][0]['keep_columns'], ['c0', 'c1', 'c2', 'c3'])
        self.assertEqual(p['projection_binding']['automatically_retained_metadata'], ['c2', 'c3'])
        q = answer(self.sample, p, ReplayModel([{'answer': ['synthetic']}]), cfg())
        self.assertEqual(q['status'], 'ok'); self.assertEqual(q['metrics']['model_calls'], 3)
        rows = json.loads(q['initial_messages'][1]['content'])['evidence']['rows']
        self.assertEqual([r['row_id'] for r in rows], ['r5'])
        self.assertIs(rows[0]['values'][1], False)
        self.assertNotIn('PRIVATE', str(p['generation_trace']) + str(q['initial_messages']))

    def test_real_source_ids_schema_and_roles_without_fixed_column_example(self):
        m = first_messages(self.sample, cfg(), 'nodes'); payload = json.loads(m[1]['content'])
        self.assertEqual(payload['required_original_left_axis_columns'], ['c0'])
        self.assertEqual(payload['executor_metadata_columns'], ['c2', 'c3'])
        response_schema = payload['response_schema']
        self.assertEqual(response_schema['required'], ['operations'])
        steps = response_schema['properties']['operations']
        self.assertEqual(steps['type'], 'array'); self.assertEqual(steps['maxItems'], 2)
        self.assertIs(steps['items'], False)
        self.assertEqual(steps['prefixItems'][0]['properties']['op']['const'], 'Delete_unrelated_column')
        self.assertEqual(steps['prefixItems'][1]['properties']['mode']['const'], 'left_nodes')
        self.assertEqual(steps['prefixItems'][0]['properties']['keep_columns']['items']['enum'],
                         ['c0', 'c1', 'c2', 'c3'])
        control = json.loads(first_messages(self.sample, cfg(), 'catalog_only')[1]['content'])
        self.assertEqual(control['response_schema']['properties']['operations']['maxItems'], 1)
        self.assertNotIn('["c0","c1"]', m[0]['content'])

    def test_same_evidence_has_same_qa_with_explicit_or_protected_metadata(self):
        messages = []
        for variant in ('catalog_only', 'nodes'):
            for columns in (['c0', 'c1'], ['c0', 'c1', 'c2', 'c3']):
                p = prepare(self.sample, ReplayModel([
                    {'operations': [dict(self.project, keep_columns=columns)]}, self.end]), cfg(), variant)
                q = answer(self.sample, p, ReplayModel([{'answer': ['x']}]), cfg(), variant)
                self.assertEqual(q['status'], 'ok'); messages.append(q['initial_messages'])
        self.assertTrue(all(m == messages[0] for m in messages))

    def test_raw_axis_error_consumes_shared_repair_and_qa_cannot_reset_it(self):
        bad = {'operations': [dict(self.project, keep_columns=['c1'])]}
        p = prepare(self.sample, ReplayModel([bad, self.first, self.end]), cfg())
        self.assertEqual(p['status'], 'prepared'); self.assertEqual(p['metrics']['repairs'], 1)
        feedback = json.loads(p['generation_trace'][1]['messages'][1]['content'])['repair_feedback']
        self.assertIn('c0', feedback['error'])
        q = answer(self.sample, p, ReplayModel([{'answer': 'wrong type'}]), cfg())
        self.assertEqual(q['status'], 'failed'); self.assertEqual(q['metrics']['model_calls'], 4)
        self.assertEqual(len(q['generation_trace']), 1)

    def test_invalid_node_rolls_back_the_entire_first_block_and_binding(self):
        bad = {'operations': [self.project, dict(self.node, node_cells=['r99:c0'])]}
        p = prepare(self.sample, ReplayModel([bad, bad]), cfg())
        self.assertEqual(p['status'], 'failed'); self.assertEqual(p['operations'], [])
        self.assertEqual(p['requested_operation_chain'], []); self.assertIsNone(p['projection_binding'])
        q = answer(self.sample, p, None, cfg())
        self.assertEqual(q['failure_stage'], 'preparation'); self.assertEqual(q['generation_trace'], [])

    def test_tampered_requests_bindings_messages_and_budget_are_rejected_before_qa(self):
        p = prepare(self.sample, ReplayModel([self.first, self.end]), cfg())
        variants = []
        x = deepcopy(p); x['requested_operation_chain'][0]['keep_columns'] = ['c0']; variants.append(x)
        x = deepcopy(p); x['projection_binding']['effective_columns'] = ['c0']; variants.append(x)
        x = deepcopy(p); x['generation_trace'][0]['messages'][0]['content'] += 'tampered'; variants.append(x)
        x = deepcopy(p); x['generation_trace'][0]['accepted'] = False; variants.append(x)
        x = deepcopy(p); x['metrics']['repairs'] = -1; variants.append(x)
        x = deepcopy(p); x['first_stage_operation_count'] = 1; variants.append(x)
        x = deepcopy(p); x['training_approved'] = True; variants.append(x)
        for altered in variants:
            with self.subTest(field=variants.index(altered)):
                q = answer(self.sample, altered, None, cfg())
                self.assertEqual(q['status'], 'failed'); self.assertEqual(q['failure_stage'], 'preparation')
                self.assertEqual(q['generation_trace'], [])

    def test_source_method_and_variant_are_bound_but_reference_is_private(self):
        p = prepare(self.sample, ReplayModel([self.first, self.end]), cfg())
        changed = deepcopy(self.sample); changed['reference'] = ['OTHER_PRIVATE']
        q = answer(changed, p, ReplayModel([{'answer': ['x']}]), cfg())
        self.assertEqual(q['status'], 'ok'); self.assertNotIn('OTHER_PRIVATE', str(q['initial_messages']))
        with self.assertRaises(ValueError): old_answer(self.sample, p, None, cfg())
        with self.assertRaises(ValueError): answer(self.sample, p, None, cfg(), 'catalog_only')
        changed['question'] = 'Another question'
        with self.assertRaises(ValueError): answer(changed, p, None, cfg())

    def test_second_phase_feedback_boundary_is_replayed_as_a_real_block(self):
        finish = {'operations': [dict(self.node, requires_feedback=True), self.end['operations'][0]]}
        # left_nodes本身不开放feedback字段；用原合法filter声明数据轮边界。
        finish['operations'][0] = {'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c0',
                                  'cmp': 'eq', 'value': 'females', 'requires_feedback': True}
        p = prepare(self.sample, ReplayModel([{'operations': [self.project]}, finish]), cfg())
        self.assertEqual(p['status'], 'prepared')
        q = answer(self.sample, p, ReplayModel([{'answer': ['x']}]), cfg())
        self.assertEqual(q['status'], 'ok')

    def test_later_projection_does_not_gain_automatic_protection(self):
        finish = {'operations': [self.project, self.end['operations'][0]]}
        p = prepare(self.sample, ReplayModel([{'operations': [self.project]}, finish]), cfg())
        self.assertEqual(p['status'], 'prepared')
        self.assertEqual(p['operations'][0]['columns'], ['c0', 'c1', 'c2', 'c3'])
        self.assertEqual(p['operations'][1]['columns'], ['c0', 'c1'])
        q = answer(self.sample, p, ReplayModel([{'answer': ['x']}]), cfg())
        self.assertEqual(q['status'], 'ok')

    def test_overflow_stays_failed_without_fabricated_qa(self):
        class TooLong:
            def generate(self, messages): raise ContextLimitError(4000, 3584)
        p = prepare(self.sample, TooLong(), cfg())
        self.assertEqual(p['status'], 'failed'); self.assertEqual(p['metrics']['input_context_overflow'], 1)
        q = answer(self.sample, p, None, cfg())
        self.assertEqual(q['generation_trace'], [])

    def test_real_collector_dispatch_keeps_old_methods_and_four_call_cap(self):
        from scripts.run_r2_training_pilot import pipeline, attempt_limit
        for variant in ('selected', 'catalog_only', 'nodes'):
            proposal = {'method': 'hitab-protected-projection-train-study-v1',
                        'variant': variant, 'groups': {'hitab': {}}}
            prep, qa, settings = pipeline(proposal)
            project = dict(self.project, keep_columns=['c0', 'c1', 'c2', 'c3']) if variant == 'selected' else self.project
            p = prep(self.sample, ReplayModel([{'operations': [project]}, self.end]), settings)
            q = qa(self.sample, p, ReplayModel([{'answer': ['x']}]), settings)
            self.assertEqual(q['status'], 'ok'); self.assertEqual(attempt_limit(proposal), 4)
        with self.assertRaises(ValueError):
            pipeline({'method': 'hitab-protected-projection-train-study-v1', 'variant': 'nodes',
                      'groups': {'wikitq': {}}})
        old = {'method': 'r2-real-train-pilot-v1', 'variant': 'R2'}
        self.assertEqual(attempt_limit(old), 3)
