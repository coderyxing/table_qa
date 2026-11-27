"""静态拒绝保留步骤号；非法删列继续拒绝，不靠放宽校验消除失败。"""
import unittest
from tableqa.core import TableState, ExecutionError, validate_plan
from tableqa.component_feedback import feedback


class PlanErrorLocationTests(unittest.TestCase):
    def test_projection_error_points_to_projection_and_is_deterministic(self):
        state=TableState.from_table({'headers':['Season','Team','Value'],'rows':[]})
        plan=[{'op':'project','columns':['c2']},
              {'op':'group_aggregate','by':['c0','c1'],'aggregations':[{'fn':'count','as':'n'}]}]
        with self.assertRaises(ExecutionError) as caught:validate_plan(state,plan)
        self.assertEqual(caught.exception.operation_index,0)
        self.assertEqual(str(caught.exception),"Projection removes future dependency: ['c0', 'c1']")
        self.assertEqual(feedback(caught.exception),{'code':'DEPENDENCY','step':0})

    def test_unavailable_and_premature_terminal_have_actual_indices(self):
        state=TableState.from_table({'headers':['Value'],'rows':[]})
        for plan,index in [([{'op':'filter','column':'missing','cmp':'eq','value':1}],0),
            ([{'op':'filter','column':'c0','cmp':'eq','value':1},
              {'op':'abstract'},{'op':'filter','column':'c0','cmp':'eq','value':1}],1)]:
            with self.assertRaises(ExecutionError) as caught:validate_plan(state,plan)
            self.assertEqual(caught.exception.operation_index,index)

    def test_numeric_and_delimiter_are_not_generic_parameters(self):
        for message,code in [("Ambiguous numeric value: 'Section (1990–2000)'",'NUMERIC_VALUE'),
                             ('Unsupported component delimiter','COMPONENT_DELIMITER')]:
            exc=ExecutionError(message);exc.operation_index=2
            self.assertEqual(feedback(exc),{'code':code,'step':2})


if __name__=='__main__':unittest.main()
