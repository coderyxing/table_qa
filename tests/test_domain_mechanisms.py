"""机制对照真实调用与修复账本，路由不读取参考或事后答案。"""
from copy import deepcopy
import unittest
from tableqa.models import ReplayModel
from tableqa.domain_supervision import envelope
from tableqa.domain_mechanisms import predict,route,localization_metrics
from tableqa.domain_pipeline import prepare
from tests.test_domain_supervision import fixture


class DomainMechanismTests(unittest.TestCase):
    def test_adaptive_valid_domain_uses_symbolic_and_text_control_skips_planner(self):
        sample,ops,_,_,cfg=fixture()
        result=predict(sample,ReplayModel([envelope(sample,ops)]),ReplayModel([{'answer':1}]),cfg)
        self.assertEqual(result['routing_decision']['path'],'symbolic')
        self.assertEqual(result['metrics']['model_calls'],2)
        result=predict(sample,ReplayModel([]),ReplayModel([{'answer':1}]),cfg,policy='always_text')
        self.assertEqual(result['metrics']['model_calls'],1)
        self.assertIsNone(result['routing_preparation'])

    def test_failed_repair_not_reset_when_switching_to_raw_table(self):
        sample,_,_,_,cfg=fixture()
        result=predict(sample,ReplayModel([{'operations':[]},{'operations':[]}]),
                       ReplayModel([{'answer':True},{'answer':1}]),cfg)
        self.assertEqual(result['routing_decision']['reason'],'execution_failed')
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['metrics']['repairs'],1)
        self.assertEqual(result['metrics']['model_calls'],3)
        self.assertEqual(len(result['generation_trace']),1)
        self.assertEqual(len(result['routing_preparation']['generation_trace']),2)

    def test_reference_mutation_does_not_change_routing(self):
        sample,ops,_,_,cfg=fixture();prepared=prepare(sample,ReplayModel([envelope(sample,ops)]),cfg,'B3')
        changed=deepcopy(sample);changed['reference']=0
        self.assertEqual(route(sample,prepared,'adaptive'),route(changed,prepared,'adaptive'))

    def test_empty_unknown_and_order_are_separate_metrics(self):
        sample,ops,_,_,_=fixture();expected=envelope(sample,ops)['step_domains'][0]
        changed=deepcopy(expected);changed['witness']['output_units']['source_rows'].reverse()
        scores=localization_metrics(changed,expected,3)
        self.assertEqual(scores['output_rows']['f1'],1.)
        self.assertFalse(scores['ordered_units_exact'])
        changed['output_rows']=None
        self.assertIsNone(localization_metrics(changed,expected,3)['output_rows']['f1'])


if __name__=='__main__':unittest.main()
