"""现有单终点表达式能覆盖同一行复合主张；不自动合并跨范围断言。"""
import unittest
from tableqa.inference import Settings
from tableqa.models import ReplayModel
from tableqa.role_pipeline import predict,replay


class CompoundAssertionTests(unittest.TestCase):
    def test_disjunction_preserves_false_case_and_multirow_is_rejected(self):
        expression={'op':'or','args':[
            {'op':'eq','args':[{'col':'c0'},{'literal':6}]},
            {'op':'eq','args':[{'col':'c0'},{'literal':10}]}]}
        for rows,label in (([[6]],1),([[10]],1),([[8]],0),([[6],[10]],None)):
            sample={'dataset':'synthetic','id':'or-case','task':'verification',
                'question':'The score is 6 or 10.','table':{'headers':['score'],'rows':rows}}
            wire={'conditions':[{'id':'claim','quote':sample['question'],'role':'assertion',
                'after':[],'input_from':'source','assertion':{'kind':'expression','expression':expression}}],
                'unresolved':False,'issues':[]}
            cfg=Settings(mode='A4',operation_protocol='four-types-v2',max_repairs=0)
            result=predict(sample,ReplayModel([wire,{'operations':[{'op':'Generate_key_rows_abstract'}]}]),
                ReplayModel([{'answer':0 if label is None else label}]),cfg,
                declaration_protocol='explicit_scope_schema')
            if label is None:
                self.assertEqual(result['status'],'failed')
                self.assertIn('requires one row',str(result['failure']))
            else:
                self.assertEqual(result['status'],'ok',result['failure'])
                self.assertEqual(result['answer'],label)
            replay(sample,result,cfg,declaration_protocol='explicit_scope_schema')

    def test_same_prepared_row_conjunction_true_and_false(self):
        for value,label in ((6,1),(10,0)):
            sample={'dataset':'synthetic','id':'compound','task':'verification',
                'question':'The score is above 4 and below 9.',
                'table':{'headers':['score'],'rows':[[value]]}}
            expression={'op':'and','args':[
                {'op':'gt','args':[{'col':'c0'},{'literal':4}]},
                {'op':'lt','args':[{'col':'c0'},{'literal':9}]}]}
            wire={'conditions':[{'id':'claim','quote':sample['question'],'role':'assertion',
                'after':[],'input_from':'source','assertion':{'kind':'expression','expression':expression}}],
                'unresolved':False,'issues':[]}
            cfg=Settings(mode='A4',operation_protocol='four-types-v2')
            result=predict(sample,ReplayModel([wire,{'operations':[{'op':'Generate_key_rows_abstract'}]}]),
                ReplayModel([{'answer':label}]),cfg,declaration_protocol='explicit_scope_schema')
            self.assertEqual(result['status'],'ok',result['failure'])
            self.assertFalse(result['declaration']['scope_compilation']['assertion_truth_evaluated'])
            self.assertEqual(result['answer'],label)
            self.assertEqual(replay(sample,result,cfg,declaration_protocol='explicit_scope_schema')['events_replayed'],3)
