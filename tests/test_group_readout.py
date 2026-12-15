import json
import unittest
from scripts.run_accuracy_study import cfg
from tableqa.group_readout import answer_counted, counted_scope
from tableqa.models import ReplayModel


class GroupTests(unittest.TestCase):
    def setUp(self):
        self.sample = dict(id='x',dataset='tabfact',task='verification',question='How many groups?',
                           table=dict(headers=['name'],rows=[['a'],['a'],['b'],['c']]))
        self.plan = dict(id='x',dataset='tabfact',status='prepared',operations=[
            dict(op='group_aggregate',by=['c0'],aggregations=[{'fn':'count','as':'n'}]),
            dict(op='select',mode='extreme',column='n',which='max'),dict(op='abstract')])

    def test_same_winner_different_number_of_groups(self):
        first = counted_scope(self.sample,self.plan)
        self.sample['table']['rows'].pop()
        second = counted_scope(self.sample,self.plan)
        self.assertEqual(first['selected'],second['selected'])
        self.assertEqual((first['group_count'],second['group_count']),(3,2))
        self.assertEqual(first['groups'][0]['source_rows'],['r0','r1'])

    def test_tie_and_filtered_domain(self):
        self.sample['table']['rows'].append(['b'])
        self.assertEqual(len(counted_scope(self.sample,self.plan)['selected']),2)
        self.plan['operations'].insert(0,dict(op='filter',column='c0',cmp='in',type='text',value=['a','c']))
        self.assertEqual(counted_scope(self.sample,self.plan)['input_rows'],['r0','r1','r3'])

    def test_no_reduction(self):
        self.sample['table']['rows'].pop(0)
        self.assertIsNone(counted_scope(self.sample,self.plan))

    def test_visible_scope_and_private_fields(self):
        self.sample.update(reference='SECRET', highlighted_cells=['SECRET'])
        self.plan['metrics'] = {'repairs':1}
        row = answer_counted(self.sample,self.plan,ReplayModel([{'answer':0}]),cfg())
        self.assertEqual(row['status'],'ok')
        self.assertNotIn('SECRET',str(row['initial_messages']))
        payload = json.loads(row['initial_messages'][1]['content'])
        self.assertEqual(len(payload['evidence']['rows']),1)
        self.assertEqual(payload['before_selection']['group_count'],3)
        self.assertEqual(payload['before_selection']['groups'][0]['values']['n'],2)
