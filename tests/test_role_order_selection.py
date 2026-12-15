"""排序/位置选择的角色边界；独立合成题，不改历史声明或契约。"""
from copy import deepcopy
import json
import unittest

from tableqa import role_scope_schema as api
from tableqa.contracts import ContractError
from tableqa.inference import Settings
from tableqa.models import ReplayModel
from tableqa.role_pipeline import predict,replay


class OrderSelectionTests(unittest.TestCase):
    def fixture(self):
        sample={'dataset':'synthetic','id':'order-role','task':'verification',
            'question':'After ascending price order, the first owner is Alba.',
            'table':{'headers':['owner','price'],'rows':[['Bryn',7],['Alba',2],['Cato',9]]}}
        sort={'op':'Groupby_or_sortby_column','mode':'sortby','column':'c1','type':'number','descending':False}
        first={'op':'Select_key_rows','mode':'first','n':1}
        wire={'conditions':[
            {'id':'order','quote':'ascending price order','role':'selection','after':[],
             'input_from':'source','operation':sort},
            {'id':'first','quote':'first','role':'selection','after':['order'],
             'input_from':'order','operation':first},
            {'id':'claim','quote':'Alba','role':'assertion','after':['first'],'input_from':'first',
             'assertion':{'kind':'cell','column':'c0','cmp':'eq','value':'Alba'}}],
            'unresolved':False,'issues':[]}
        return sample,wire,{'operations':[sort,first,{'op':'Generate_key_rows_abstract'}]}

    def test_sort_and_first_selection_execute_with_true_and_false_claim(self):
        for owner,label in [('Alba',1),('Dune',0)]:
            sample,wire,plan=self.fixture()
            sample['question']=sample['question'].replace('Alba',owner)
            wire['conditions'][-1]['quote']=owner;wire['conditions'][-1]['assertion']['value']=owner
            cfg=Settings(mode='A4',operation_protocol='four-types-v2')
            result=predict(sample,ReplayModel([wire,plan]),ReplayModel([{'answer':label}]),cfg,
                declaration_protocol='explicit_scope_schema')
            self.assertEqual(result['status'],'ok',result['failure'])
            self.assertEqual(result['answer'],label)
            self.assertEqual(replay(sample,result,cfg,declaration_protocol='explicit_scope_schema')['events_replayed'],3)

    def test_sort_or_first_mislabeled_statistic_still_rejected(self):
        sample,wire,_=self.fixture()
        for index in (0,1):
            changed=deepcopy(wire);changed['conditions'][index]['role']='statistic'
            with self.assertRaisesRegex(ContractError,'Statistic role requires aggregation'):
                api.parse(sample,json.dumps(changed),api.request(sample)['binding'])
