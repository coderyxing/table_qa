import json
import unittest
from copy import deepcopy

from scripts.run_accuracy_study import cfg
from tableqa.failure_readout import recover
from tableqa.models import ReplayModel


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.s = dict(id='s', dataset='wikitq', task='short', question='Which?', reference=['SECRET'],
                      table=dict(headers=['key', 'value'], rows=[['a', '0'], ['a', '']]))
        self.p = dict(id='s', dataset='wikitq', status='failed', failure={'message':'SECRET'},
                      operations=[{'op':'bad'}], metrics={'repairs':1})

    def test_preserve_cells_and_keep_failed_chain_separate(self):
        old = deepcopy(self.p)
        row = recover(self.s, self.p, ReplayModel([{'answer':['0']}]), cfg())
        self.assertEqual(self.p, old)
        self.assertEqual(row['status'], 'ok')
        self.assertNotIn('SECRET', str(row['initial_messages']))
        self.assertEqual(json.loads(row['initial_messages'][1]['content'])['evidence'], self.s['table'])

    def test_refuse_success_or_wrong_source(self):
        for changes in ({'id':'other'}, {'status':'prepared'}, {'dataset':'tabfact'}):
            with self.assertRaises(ValueError):
                recover(self.s, dict(self.p, **changes), None, cfg())

    def test_no_extra_repair(self):
        row = recover(self.s, self.p, ReplayModel([{'answer':0}, {'answer':['0']}]), cfg())
        self.assertEqual(row['status'], 'failed')
        self.assertEqual(len(row['generation_trace']), 1)
