import json
import unittest

from scripts.run_accuracy_study import cfg
from tableqa.accuracy import direct_preparation
from tableqa.evidence_scope import ComparisonScope
from tableqa.hitab_pipeline import prepare
from tableqa.models import ReplayModel
from tableqa.paper_candidates import answer_candidate, comparison_summary, plan_wikitq
from tableqa.representation import restored_rows
from tests import test_hitab as hitab_fixtures


def sample(dataset, task):
    return {'id': 'fixture', 'dataset': dataset, 'task': task,
            'question': 'What is the score for North?', 'reference': 'PRIVATE_REFERENCE',
            'table': {'headers': ['Team', 'Score', 'Score'],
                      'rows': [['North', '2', '1'], ['West', '10', '2'], ['East', '10', '0']]}}


def payload(result):
    return json.loads(result['initial_messages'][1]['content'])


class PaperCandidatesTests(unittest.TestCase):
    def test_wikitq_planner_keeps_original_column_ids_for_duplicate_headers(self):
        source = sample('wikitq', 'short')
        model = ReplayModel([{'operations': [{'op': 'Generate_key_rows_abstract'}]}])
        result = plan_wikitq(source, model, cfg())
        self.assertEqual(result['status'], 'prepared')
        prompt = result['generation_trace'][0]['messages'][1]['content']
        hints = json.loads(prompt)['column_binding_hints']
        self.assertEqual([hint['column'] for hint in hints], ['c1', 'c2', 'c0'])
        self.assertEqual(hints[-1]['matches'], [['r0:c0', 'North']])
        self.assertNotIn(source['reference'], prompt)

    def test_tabfact_scope_compares_all_declared_rows_and_retains_ties(self):
        source = sample('tabfact', 'verification')
        prep = direct_preparation(source)
        scope = ComparisonScope(('r0', 'r1', 'r2'), ('c0', 'c1'))
        audit, comparison = comparison_summary(source, restored_rows(source, prep)[:1], scope, 'c1', 'max')
        self.assertEqual(audit['status'], 'insufficient_scope')
        self.assertEqual([row['row_id'] for row in comparison['ties']], ['r1', 'r2'])
        result = answer_candidate(source, prep, ReplayModel([{'answer': 0}]), cfg(),
                                  scope=scope, measure='c1', extreme='max')
        self.assertEqual(payload(result)['executed_comparison'], comparison)
        source['table']['rows'][2][1] = 'N/A'
        _, comparison = comparison_summary(source, [], scope, 'c1', 'max')
        self.assertIsNone(comparison)

    def test_fetaqa_keeps_order_types_duplicate_headers_and_provenance(self):
        source = sample('fetaqa', 'freeform')
        prep = direct_preparation(source)
        result = answer_candidate(source, prep, ReplayModel([{'answer': 'A supported sentence.'}]), cfg())
        actual = payload(result)['evidence']
        rows = restored_rows(source, prep)
        self.assertEqual(actual['columns'], [{k: f[k] for k in ('column', 'header')} for f in rows[0]['fields']])
        self.assertEqual(actual['rows'][0], {'row_id': 'r0', 'attributes': {'c0': 'North', 'c1': '2', 'c2': '1'},
                                            'source_cells': ['r0:c0', 'r0:c1', 'r0:c2']})
        self.assertNotIn(source['reference'], str(result['initial_messages']))

    def test_hitab_adds_real_parent_paths_for_retained_sources(self):
        source = hitab_fixtures.HiTabAdapterTests().sample()
        operations = [{'op': 'Select_key_rows', 'mode': 'filter', 'column': 'c0',
                       'cmp': 'eq', 'value': '2021', 'type': 'text'}, {'op': 'Generate_key_rows_abstract'}]
        prep = prepare(source, ReplayModel([{'operations': operations}]), cfg())
        result = answer_candidate(source, prep, ReplayModel([{'answer': [0]}]), cfg())
        paths = payload(result)['retained_source_header_paths']
        self.assertEqual(paths['row_paths'], {'r3': [[['r3:c0', '2021']]]})
        self.assertIn([['r0:c1', 'Metric'], ['r1:c1', 'A']], paths['column_paths']['c1'])
        self.assertNotIn('TARGET_SECRET', str(result['initial_messages']))
