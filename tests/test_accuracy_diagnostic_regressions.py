"""对真实故障做分析型回归：不能把错误AND自动改成OR或把缺失审核当成零质量。"""
from copy import deepcopy
import unittest

from tableqa.accuracy import prepare,answer,contradictory_equalities
from tableqa.accuracy_training import validate_training_source,TrainingSourceError,pilot_gate
from tableqa.core import TableState,run_plan
from tableqa.data import example
from tableqa.experiments import settings
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES


class AccuracyDiagnosticRegressions(unittest.TestCase):
    def test_intersection_is_correctly_empty_while_membership_keeps_both_years(self):
        state=TableState.from_table({'headers':['Year','Single'],'rows':[['1997','Flash'],['1998','Deeper Love']]})
        bad=[{'op':'filter','column':'c0','cmp':'eq','value':'1997'},
             {'op':'filter','column':'c0','cmp':'eq','value':'1998'},{'op':'abstract'}]
        result,_=run_plan(state,bad)
        self.assertEqual(result.rows,[])
        self.assertEqual(len(contradictory_equalities(bad)),1)
        correct=[{'op':'filter','column':'c0','cmp':'in','value':['1997','1998']},{'op':'abstract'}]
        result,_=run_plan(state,correct)
        self.assertEqual(len(result.rows),2)
        self.assertEqual(contradictory_equalities(correct),[])

    def test_new_aggregate_column_does_not_inherit_old_equality(self):
        ops=[{'op':'filter','column':'c0','cmp':'eq','value':'1997'},
             {'op':'group_aggregate','by':[],'aggregations':[{'fn':'count','as':'c0'}]},
             {'op':'filter','column':'c0','cmp':'eq','value':'1'}]
        self.assertEqual(contradictory_equalities(ops),[])

    def test_missing_review_and_wrong_answer_are_distinguished(self):
        s=example('tabfact','train','q','t',['x'],[[1]],'x is 1',1)
        cfg=settings('A4',operation_protocol=FOUR_TYPES,compact=True,max_repairs=1)
        prep=prepare(s,ReplayModel([{'operations':[{'op':'Generate_key_rows_abstract'}]}]),cfg,'ABC')
        pred=answer(s,prep,ReplayModel([{'answer':1}]),cfg,'ABC')
        with self.assertRaises(TrainingSourceError) as e:validate_training_source(s,prep,pred,None,1)
        self.assertEqual(e.exception.code,'review_missing')
        with self.assertRaises(TrainingSourceError) as e:validate_training_source(s,prep,pred,None,0)
        self.assertEqual(e.exception.code,'answer_mismatch')
        failed=deepcopy(pred);failed.update(status='failed',answer=None)
        with self.assertRaises(TrainingSourceError) as e:validate_training_source(s,prep,failed,None,0)
        self.assertEqual(e.exception.code,'pipeline_failed')

    def test_missing_reviews_are_unknown_quality_not_zero_and_never_enable_training(self):
        tabfact=pilot_gate(100,0,True,pending_review=61)
        self.assertIsNone(tabfact['qualified_rate'])
        self.assertEqual(tabfact['qualified_rate_upper_bound'],.61)
        self.assertEqual(tabfact['gate_state'],'below_possible_quality_threshold')
        self.assertFalse(tabfact['expansion_allowed'])
        fetaqa=pilot_gate(100,0,True,pending_review=74)
        self.assertEqual(fetaqa['gate_state'],'awaiting_review')
        self.assertFalse(fetaqa['expansion_allowed'])


if __name__=='__main__':unittest.main()
