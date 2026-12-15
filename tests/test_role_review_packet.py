"""复核包不泄露运行裁决，首候选不被修复结果替代，漏标不能静默跳过。"""
import unittest
import json
from scripts.build_role_review_packet import candidates,validate_reviews,FIELDS


class RoleReviewPacketTests(unittest.TestCase):
    def test_program_scope_review_keeps_actual_first_plan_scope_without_private_audit(self):
        sample,record=self.fixture()
        payload={'role_conditions':[{'id':'a'}],'role_scope_inputs':{'a':'source'},
                 'scope_compilation':'PRIVATE_AUDIT','repair_feedback':'PRIVATE_FEEDBACK'}
        record['declaration']={'scope_inputs':{'a':'CHANGED_FINAL'}}
        record['generation_trace'].append({'phase':'plan','response':{'text':'FIRST_PLAN'},
            'messages':[{'role':'system','content':'system'},{'role':'user','content':json.dumps(payload)}]})
        packet,_=candidates([sample],[record]);plan=next(p for p in packet if p['kind']=='plan')
        self.assertEqual(plan['declaration_visible_to_planner'],
                         {'role_conditions':[{'id':'a'}],'role_scope_inputs':{'a':'source'}})
        self.assertNotIn('PRIVATE',str(plan))

    def fixture(self):
        sample={'dataset':'tabfact','id':'synthetic','question':'A statement','table':{'headers':['x'],'rows':[[1]]},
                'reference':'PRIVATE_LABEL','highlighted_cells':[[0,0]]}
        record={'dataset':'tabfact','id':'synthetic','answer':'PRIVATE_QA','status':'failed','failure':'PRIVATE_GUARD',
            'generation_trace':[{'phase':'declaration','response':{'text':'FIRST_DECLARATION'},'accepted':False},
                                {'phase':'declaration','response':{'text':'REPAIRED_DECLARATION'},'accepted':True},
                                {'phase':'qa','response':{'text':'PRIVATE_QA'},'accepted':False}]}
        return sample,record

    def test_first_candidate_and_private_fields_are_separated(self):
        sample,record=self.fixture();packet,coverage=candidates([sample],[record])
        self.assertEqual(len(packet),1)
        self.assertEqual(packet[0]['candidate_text'],'FIRST_DECLARATION')
        self.assertFalse(coverage[0]['stages']['plan']['candidate_present'])
        self.assertNotIn('PRIVATE',str(packet))
        self.assertNotIn('accepted',packet[0])
        record['generation_trace'][0]['response']=None
        self.assertEqual(candidates([sample],[record])[0],[])

    def test_missing_unknown_duplicate_and_kind_mismatch_rejected(self):
        sample,record=self.fixture();packet,_=candidates([sample],[record])
        review={'review_key':packet[0]['review_key'],'kind':'declaration','reviewer_id':'Reviewer1','reviewer_type':'AI',
                **{field:True for field in FIELDS['declaration']}}
        self.assertEqual(validate_reviews(packet,[review])['candidates_covered'],1)
        for reviews in ([],[review,review],[{**review,'legal':None}],[{**review,'kind':'plan'}]):
            with self.assertRaises(ValueError):validate_reviews(packet,reviews)
