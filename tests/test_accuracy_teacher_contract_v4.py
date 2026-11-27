"""R4应保留已验证R2约束，并继续隔离答案与QA提示。"""
import unittest
from scripts.run_accuracy_teacher_contract_v4 import prepare,initial_messages,qa_answer
from scripts.run_accuracy_study import cfg
from tableqa.data import example
from tableqa.models import ReplayModel
from tableqa.accuracy_repair import PLAN_RULES,answer

class TeacherV4Tests(unittest.TestCase):
    def test_preserves_r2_rules_and_runtime_preflight(self):
        s=example('wikitq','validation','q','t',['Year','Item'],[['2001','A'],['2002','B']],'Which items appeared in 2001 and 2002?',['SECRET'])
        ops=[{'op':'Select_key_rows','mode':'filter','column':'c0','cmp':'in','value':['2001','2002'],'type':'text'},{'op':'Generate_key_rows_abstract'}]
        p=prepare(s,ReplayModel([{'operations':ops}]),cfg())
        self.assertEqual(p['status'],'prepared')
        messages=initial_messages(s,cfg())
        self.assertEqual(messages,p['generation_trace'][0]['messages'])
        self.assertIn(PLAN_RULES,messages[0]['content'])
        self.assertNotIn('SECRET',str(messages))
        old=answer(s,p,ReplayModel([{'answer':['A','B']}]),cfg(),'R2')
        new=qa_answer(s,p,ReplayModel([{'answer':['A','B']}]),cfg())
        self.assertEqual(old['initial_messages'],new['initial_messages'])
        self.assertEqual(new['teacher_variant'],'R4')
        self.assertNotEqual(old['method_hash'],new['method_hash'])
