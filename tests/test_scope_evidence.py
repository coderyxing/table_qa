"""范围候选的真实执行与信息隔离，不把告警当正确答案。"""
from copy import deepcopy
import unittest

from tableqa.data import example
from tableqa.experiments import settings
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES
from tableqa.scope_evidence import audit,prepare,answer


class ScopeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.sample=example('tabfact','train','q','t',['Year','Country'],
                            [['2005','North'],['2005','South']],
                            'Only North appears in 2005.',0)
        self.cfg=settings('A4',operation_protocol=FOUR_TYPES,compact=True,max_repairs=1)

    def test_exclusive_population_loss_is_warning_not_execution_rejection(self):
        ops=[{'op':'filter','column':'c1','cmp':'eq','value':'North','type':'text'},{'op':'abstract'}]
        result=audit(self.sample,ops)
        self.assertEqual(result['final_rows'],1)
        self.assertEqual(result['events'][0]['code'],'CHECK_COMPARISON_POPULATION')
        self.assertFalse(result['semantic_approval'])

    def test_repeated_filters_report_actual_empty_step(self):
        ops=[{'op':'filter','column':'c1','cmp':'eq','value':value,'type':'text'} for value in ['North','South']]
        result=audit(self.sample,ops)
        self.assertEqual([x['step'] for x in result['events'] if x['code']=='SELECTION_BECAME_EMPTY'],[1])

    def test_legal_empty_and_empty_source_are_not_rejected(self):
        result=audit(self.sample,[{'op':'filter','column':'c0','cmp':'eq','value':'1900','type':'text'}])
        self.assertEqual(result['final_rows'],0)
        empty=deepcopy(self.sample);empty['table']['rows']=[]
        self.assertEqual(audit(empty,[{'op':'abstract'}])['events'],[])

    def test_nonquantified_question_does_not_claim_population_warning(self):
        sample=deepcopy(self.sample);sample['question']='Find North.'
        result=audit(sample,[{'op':'filter','column':'c1','cmp':'eq','value':'North','type':'text'}])
        self.assertEqual(result['events'],[])

    def test_real_prepare_qa_reference_isolation_and_binding(self):
        plan={'operations':[{'op':'Generate_key_rows_abstract'}]}
        first=prepare(self.sample,ReplayModel([plan]),self.cfg)
        changed=deepcopy(self.sample);changed['reference']='PRIVATE_SENTINEL'
        second=prepare(changed,ReplayModel([plan]),self.cfg)
        self.assertEqual(first['generation_trace'],second['generation_trace'])
        result=answer(self.sample,first,ReplayModel([{'answer':0}]),self.cfg)
        self.assertEqual(result['answer'],0)
        self.assertFalse(result['training_approved'])
        tampered=deepcopy(first);tampered['scope_evidence_audit']['final_rows']=99
        with self.assertRaisesRegex(ValueError,'audit differs'):
            answer(self.sample,tampered,ReplayModel([]),self.cfg)


if __name__=='__main__':unittest.main()
