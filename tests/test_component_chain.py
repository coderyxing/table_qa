"""完整候选链的依赖、行域、QA边界、回滚及旧标量等价验收。"""
from copy import deepcopy
import unittest

from tableqa.component_chain import run_component_chain
from tableqa.core import TableState, ExecutionError, run_plan
from tableqa.operation_language import decode_operations, FOUR_TYPES


def fixture():
    return TableState.from_table({'headers':['Season','Record','Note'],
        'rows':[['A','8–3','x'],['B','11–4','y'],['Total','19–7','z']]})


def chain():
    return [
        {'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'in','value':['A','B']},
        {'op':'Delete_unrelated_column','keep_columns':['c0','c1']},
        {'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
         'aggregations':[{'fn':'sum','column':'c1','as':label,'component':
            {'delimiter':'–','parts':2,'index':i,'label':label}} for i,label in enumerate(['wins','losses'])]},
        {'op':'Generate_key_rows_abstract'}]


class ComponentChainTests(unittest.TestCase):
    def test_whole_chain_retains_exact_selected_domain_and_qa_boundary(self):
        state=fixture();before=deepcopy(state);plan=chain();frozen=deepcopy(plan)
        result,trace=run_component_chain(state,plan)
        self.assertEqual(result.rows,[{'wins':19,'losses':7}])
        self.assertTrue(result.abstracts_ready)
        self.assertFalse(result.answered)
        self.assertEqual(trace[2]['component_audit']['input_row_ids'],['r0','r1'])
        self.assertEqual(result.lineage['g0']['wins'],{'r0:c1','r1:c1'})
        self.assertEqual(state,before)
        self.assertEqual(plan,frozen)

    def test_projection_cannot_remove_a_later_source(self):
        plan=chain();plan[1]['keep_columns']=['c0']
        with self.assertRaisesRegex(ExecutionError,'Projection removes future dependency'):
            run_component_chain(fixture(),plan)

    def test_parse_failure_in_later_step_rolls_back_whole_call(self):
        state=fixture();state.rows[1]['c1']='N/A';before=deepcopy(state)
        with self.assertRaises(ExecutionError) as caught:run_component_chain(state,chain())
        self.assertEqual(caught.exception.operation_index,2)
        self.assertEqual(state,before)

    def test_compound_output_can_be_used_by_later_selection(self):
        plan=chain();plan.insert(3,{'op':'Select_key_rows','mode':'filter','column':'wins','cmp':'gt','value':18,'type':'number'})
        result,trace=run_component_chain(fixture(),plan)
        self.assertEqual(result.rows,[{'wins':19,'losses':7}])
        self.assertEqual(len(trace),5)

    def test_scalar_only_chain_matches_old_executor_exactly(self):
        plan=[chain()[0],{'op':'Groupby_or_sortby_column','mode':'groupby','by':[],
              'aggregations':[{'fn':'count','as':'n'}]},chain()[-1]]
        a,_=run_component_chain(fixture(),plan)
        b,_=run_plan(fixture(),decode_operations(plan,FOUR_TYPES))
        self.assertEqual(a,b)

    def test_budget_terminal_feedback_and_unknown_operation_are_not_bypassed(self):
        feedback=chain();feedback[0]['requires_feedback']=True
        for plan in [[],chain()[:-1],chain()*3,feedback,[{'op':'derive'},chain()[-1]],chain()+[chain()[0]]]:
            with self.subTest(plan=plan),self.assertRaises(ExecutionError):run_component_chain(fixture(),plan)

    def test_invalid_component_reports_its_real_step_even_on_empty_domain(self):
        state=TableState.from_table({'headers':['Season','Record','Note'],'rows':[]})
        plan=chain();plan[2]['aggregations'][0]['component']['index']=False
        with self.assertRaises(ExecutionError) as caught:run_component_chain(state,plan)
        self.assertEqual(caught.exception.operation_index,2)


if __name__=='__main__':unittest.main()
