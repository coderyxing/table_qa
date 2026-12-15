"""五策略校准保留未覆盖候选，严格区分输入域/输出域与执行失败。"""
import unittest
from scripts.calibrate_condition_declarations import decide, summarize, POLICIES


class CalibrationTests(unittest.TestCase):
    def fixture(self):
        sample={'question':'Only A','table':{'headers':['Name'],'rows':[['A'],['B']]}}
        predicate={'op':'filter','column':'c0','cmp':'eq','value':'A'}
        operations=[predicate,{'op':'answer','columns':['c0']}]
        declaration={'status':'parsed','declaration':{'hard_check_eligible':True,
            'conditions':[{'id':'name','quote':'A','question_span':[5,6],'operation':predicate,'after':[]}],
            'domains':[{'condition_id':'name','status':'resolved','input_rows':['r0','r1'],'output_rows':['r1']}]}}
        return sample,operations,declaration

    def test_output_guard_is_distinct_from_input_and_plain_conditions(self):
        sample,operations,declaration=self.fixture()
        for policy in POLICIES[:3]:self.assertTrue(decide(sample,operations,declaration,policy)['accepted'])
        for policy in POLICIES[3:]:
            result=decide(sample,operations,declaration,policy)
            self.assertFalse(result['accepted'])
            self.assertEqual(result['reason'],'condition_or_domain_rejection')

    def test_unavailable_is_covered_by_denominator_not_semantically_passed(self):
        sample,operations,_=self.fixture();declaration={'status':'invalid'}
        decisions={p:decide(sample,operations,declaration,p) for p in POLICIES}
        self.assertEqual(decisions['input_if_resolved']['reason'],'accepted_without_semantic_guard')
        self.assertFalse(decisions['declaration_required']['accepted'])
        case={'candidate_hash':'synthetic','legal':True,'decisions':decisions}
        point=summarize([case],'declaration_required')
        self.assertEqual(point['legal_candidates'],1)
        self.assertEqual(point['false_rejected'],1)
        case['legal']=None
        with self.assertRaises(ValueError):summarize([case],'declaration_required')
