"""分量聚合候选的真执行、来源、回滚与旧协议隔离。"""
from copy import deepcopy
import unittest

from tableqa.core import TableState, ExecutionError, execute
from tableqa.operation_language import lower_operation, FOUR_TYPES
from tableqa.component_aggregation import execute_component_groupby, parse_component


def declaration(index=0, parts=2):
    return {'delimiter':'–','parts':parts,'index':index,'label':['wins','losses','draws'][index]}


def operation():
    return {'op':'Groupby_or_sortby_column','mode':'groupby','by':['c0'],
            'aggregations':[{'fn':'sum','column':'c1','as':'wins','component':declaration()},
                            {'fn':'sum','column':'c1','as':'losses','component':declaration(1)}]}


class ComponentAggregationTests(unittest.TestCase):
    def test_actual_grouped_results_spans_and_original_lineage(self):
        state=TableState.from_table({'headers':['Team','Record'], 'rows':[['A','8–3'],['A','11–4'],['B','0–0']]})
        before=state.signature(); op=operation(); frozen=deepcopy(op)
        result,audit=execute_component_groupby(state,op)
        self.assertEqual(result.rows,[{'c0':'A','wins':19,'losses':7},{'c0':'B','wins':0,'losses':0}])
        self.assertEqual(result.lineage['g0']['wins'],{'r0:c1','r1:c1'})
        self.assertEqual(result.columns,['c0','wins','losses'])
        for entry in audit['extractions']:
            self.assertEqual(entry['source_value'][entry['start']:entry['end']],entry['value'])
        self.assertEqual(state.signature(),before)
        self.assertEqual(op,frozen)
        self.assertEqual(audit['semantic_correctness'],'not_proven')

    def test_failure_after_successful_rows_rolls_back(self):
        for invalid in [None,'N/A','1–','1–2–3','1–2 (.333)','-1–2','1–+2','1–two']:
            state=TableState.from_table({'headers':['Team','Record'],'rows':[['A','8–3'],['A',invalid]]})
            before=deepcopy(state)
            with self.subTest(invalid=invalid),self.assertRaises(ExecutionError):
                execute_component_groupby(state,operation())
            self.assertEqual(state,before)

    def test_empty_domain_still_validates_and_preserves_empty_numeric_semantics(self):
        state=TableState.from_table({'headers':['Team','Record'],'rows':[]})
        result,audit=execute_component_groupby(state,operation())
        self.assertEqual(result.rows,[])
        self.assertEqual(audit['extractions'],[])
        for change in [{'index':True},{'parts':4},{'label':''},{'delimiter':'/'}]:
            op=operation();op['aggregations'][0]['component'].update(change)
            with self.assertRaises(ExecutionError):execute_component_groupby(state,op)
        op=operation();op['by']=[]
        with self.assertRaisesRegex(ExecutionError,'Empty numeric'):execute_component_groupby(state,op)

    def test_full_tuple_validation_and_three_components(self):
        value,span=parse_component(' 8 – 3 – 1 ',declaration(2,3))
        self.assertEqual(value,1)
        self.assertEqual(span['value'],'1')
        # 可以机械拆出年份，但不赋予胜负含义；调用方必须单独核实语义。
        self.assertEqual(parse_component('2020–2021',declaration())[0],2020)

    def test_unavailable_column_count_and_duplicates_reject(self):
        state=TableState.from_table({'headers':['Team','Record'],'rows':[]})
        for change in [{'column':'missing'},{'fn':'count'},{'as':'c0'},{'fn':'median'}]:
            op=operation();op['aggregations'][0].update(change)
            with self.subTest(change=change),self.assertRaises(ExecutionError):execute_component_groupby(state,op)

    def test_old_protocol_stays_closed_and_scalar_execution_unchanged(self):
        with self.assertRaises(ExecutionError):lower_operation(operation(),FOUR_TYPES)
        state=TableState.from_table({'headers':['Team','Value'],'rows':[['A',2],['A',3]]})
        scalar={'op':'group_aggregate','by':[],'aggregations':[{'fn':'sum','column':'c1','as':'n'}]}
        self.assertEqual(execute(state,scalar).rows,[{'n':5}])

    def test_internal_name_collision_is_hidden_and_other_aggregates_use_original_column(self):
        state=TableState.from_table({'headers':['Team','Record'],'rows':[['A','8–3'],['A','11–4']]})
        op=operation();op['aggregations'][0]['as']='__component_0'
        op['aggregations'].append({'fn':'count','as':'rows'})
        result,_=execute_component_groupby(state,op)
        self.assertEqual(result.rows,[{'c0':'A','__component_0':19,'losses':7,'rows':2}])

    def test_declared_domain_is_used_without_silently_removing_totals(self):
        state=TableState.from_table({'headers':['Season','Record'],'rows':[['A','8–3'],['B','11–4'],['Total','19–7']]})
        op=operation();op['by']=[]
        result,audit=execute_component_groupby(state,op)
        self.assertEqual(result.rows,[{'wins':38,'losses':14}])
        self.assertEqual(audit['input_row_ids'],['r0','r1','r2'])
        self.assertEqual(audit['range_correctness'],'not_proven')
        # 算子不能靠猜测删Total；调用方先选择正确行域，结果才有相应口径。
        selected=execute(state,{'op':'select','mode':'first','n':2})
        result,_=execute_component_groupby(selected,op)
        self.assertEqual(result.rows,[{'wins':19,'losses':7}])

    def test_other_numeric_functions_and_scalar_column_can_coexist(self):
        state=TableState.from_table({'headers':['Team','Record','Score'],'rows':[['A','8–3',5],['A','12–4',7]]})
        for fn,expected in [('mean',10),('min',8),('max',12)]:
            op=operation();op['aggregations'][0]['fn']=fn
            op['aggregations'].append({'fn':'sum','column':'c2','as':'score'})
            result,_=execute_component_groupby(state,op)
            self.assertEqual(result.rows,[{'c0':'A','wins':expected,'losses':7,'score':12}])


if __name__=='__main__':unittest.main()
