"""纯合成验收；fixture 审核身份不是实际真人批准，不产出正式训练数据。"""
from copy import deepcopy
import unittest

from tableqa.data import example
from tableqa.experiments import settings
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES
from tableqa.domain_supervision import (CHECKS,make_packet,review_template,approve,build_record,
                                        validate_record,replay_domains,envelope,verify_envelope,plan_messages)
from tableqa.domain_pipeline import prepare,answer
from tableqa.domain_objective import encode_episode,target_parts


class OffsetTokenizer:
    """固定长度字符块用于边界/预算测试，不能当真实 tokenizer 预算证据。"""
    eos_token_id=1
    def apply_chat_template(self,messages,**kwargs):
        return '\n'.join(m['content'] for m in messages)+'\nassistant:'
    def encode(self,text,**kwargs):return [2+sum(map(ord,text[i:i+4]))%29 for i in range(0,len(text),4)]
    def __call__(self,text,**kwargs):
        return {'input_ids':self.encode(text),'offset_mapping':[(i,min(i+4,len(text))) for i in range(0,len(text),4)]}


def fixture(group='B3'):
    sample=example('tabfact','train','synthetic-q','synthetic-t',['Year','Name'],
                   [['2001','A'],['2002','B'],['2002','C']],
                   'There are events in 2001 and 2002.',1)
    operations=[{'op':'filter','column':'c0','cmp':'in','value':['2001','2002'],'type':'text'}, {'op':'abstract'}]
    packet=make_packet(sample,operations,[{'id':'years','quote':'2001 and 2002'}])
    reviews=[]
    for identity in ['SYNTHETIC_FIXTURE_A','SYNTHETIC_FIXTURE_B']:
        review=review_template(packet)
        review.update(reviewer_type='human',reviewer_id=identity,checks=dict.fromkeys(CHECKS,True))
        review['negative_invalid']=dict.fromkeys(review['negative_invalid'],True)
        reviews.append(review)
    cfg=settings('A4',operation_protocol=FOUR_TYPES,compact=True,max_repairs=1)
    return sample,operations,packet,reviews,cfg


class DomainSupervisionTests(unittest.TestCase):
    def test_group_units_not_collapsed_to_row_union(self):
        sample,_,_,_,_=fixture()
        operations=[{'op':'group_aggregate','by':['c0'],'aggregations':[{'fn':'count','as':'n'}]}, {'op':'abstract'}]
        domains,_=replay_domains(sample,operations)
        witness=domains[0]['witness']
        self.assertEqual(witness['input_units'],{'source_rows':['r0','r1','r2']})
        self.assertEqual(witness['output_units'],{'groups':[['r0'],['r1','r2']]})
        self.assertEqual(domains[0]['input_rows'],domains[0]['output_rows'])

    def test_order_empty_and_tamper(self):
        sample,_,_,_,_=fixture()
        ops=[{'op':'sort','column':'c0','descending':True,'type':'number'}, {'op':'abstract'}]
        value=envelope(sample,ops)
        self.assertEqual(value['step_domains'][0]['witness']['output_units'],{'source_rows':['r1','r2','r0']})
        value['step_domains'][0]['witness']['output_units']['source_rows'].reverse()
        with self.assertRaisesRegex(ValueError,'differ'):verify_envelope(sample,value)
        ops=[{'op':'filter','column':'c0','cmp':'eq','value':'1900','type':'text'}, {'op':'abstract'}]
        self.assertEqual(envelope(sample,ops)['step_domains'][0]['output_rows'],[])

    def test_equivalent_domain_encodings_allowed_but_unknown_rejected(self):
        sample,ops,_,_,_=fixture();value=envelope(sample,ops)
        value['step_domains'][0]['input_rows']={'ranges':[[0,2]]}
        value['step_domains'][0]['witness']['input_units']={'source_rows':{'ranges':[[0,2]]}}
        self.assertEqual(verify_envelope(sample,value),ops)
        value['step_domains'][0]['input_rows']=None
        with self.assertRaisesRegex(ValueError,'Unknown'):verify_envelope(sample,value)

    def test_review_unknown_ai_disagreement_and_source_leakage(self):
        sample,_,packet,reviews,_=fixture()
        for value in [None,False]:
            bad=deepcopy(reviews);bad[0]['checks']['domains_valid']=value
            with self.assertRaises(ValueError):approve(packet,bad)
        bad=deepcopy(reviews);bad[0]['reviewer_type']='AI'
        with self.assertRaises(ValueError):approve(packet,bad)
        bad=deepcopy(reviews);bad[1]['reviewer_id']=bad[0]['reviewer_id']
        with self.assertRaises(ValueError):approve(packet,bad)
        blocked=deepcopy(sample);blocked.update(id='different-question',table_id='alias',split='validation')
        blocked['table']['rows'].reverse()
        with self.assertRaisesRegex(ValueError,'overlap'):approve(packet,reviews,[blocked])

    def test_packet_and_training_record_reconstruction(self):
        _,_,packet,reviews,cfg=fixture()
        record=build_record(packet,reviews,cfg,'B3')
        self.assertEqual(validate_record(record,cfg,[]),record)
        record['positive']['step_domains'][0]['output_rows']=[]
        with self.assertRaisesRegex(ValueError,'reconstruction'):validate_record(record,cfg,[])
        bad=deepcopy(packet);bad['payload']['sample']['split']='validation'
        with self.assertRaises(ValueError):approve(bad,reviews)

    def test_joint_inference_same_prompt_and_metadata_warning_only(self):
        sample,ops,packet,reviews,cfg=fixture()
        value=envelope(sample,ops);value['step_domains'][0]['output_rows']=[]
        prepared=prepare(sample,ReplayModel([value]),cfg,'B3')
        self.assertEqual(prepared['status'],'prepared')
        self.assertEqual(prepared['domain_audit']['status'],'warning')
        self.assertEqual(prepared['generation_trace'][0]['messages'],plan_messages(sample,cfg,'B3'))
        record=build_record(packet,reviews,cfg,'B3')
        self.assertEqual(record['messages'],prepared['generation_trace'][0]['messages'])
        result=answer(sample,prepared,ReplayModel([{'answer':1}]),cfg,'B3')
        self.assertEqual(result['answer'],1)
        self.assertEqual(result['metrics']['repairs'],0)
        tampered=deepcopy(prepared);tampered['metrics']['repairs']=1
        with self.assertRaisesRegex(ValueError,'differs'):answer(sample,tampered,ReplayModel([]),cfg,'B3')

    def test_reference_does_not_change_messages_and_group_ablation_masks(self):
        sample,_,packet,reviews,cfg=fixture()
        first=plan_messages(sample,cfg,'B3');sample['reference']='PRIVATE_SENTINEL'
        self.assertEqual(plan_messages(sample,cfg,'B3'),first)
        for group in ['B0','B1','B2','B3','B4']:
            record=build_record(packet,reviews,cfg,group)
            episode=encode_episode(record,OffsetTokenizer())
            self.assertEqual(episode['negative'] is not None,group in {'B1','B3','B4'})
            self.assertEqual(2 in episode['positive']['parts'],group in {'B2','B3','B4'})
            self.assertTrue(all(p==0 for p,l in zip(episode['positive']['parts'],episode['positive']['labels']) if l==-100))
            self.assertEqual(max(episode['positive']['weights']),2 if group=='B4' else 1)
            if episode['negative']:
                self.assertNotIn(2,episode['negative']['parts'])
        record=build_record(packet,reviews,cfg,'B0');record['qa_target']='x'*2100
        with self.assertRaisesRegex(ValueError,'budget'):encode_episode(record,OffsetTokenizer())

    def test_pair_score_ignores_domain_and_answer(self):
        _,_,packet,reviews,cfg=fixture();record=build_record(packet,reviews,cfg,'B3')
        text,spans=target_parts(record)
        scored=''.join(text[a:b] for a,b,_,_,s in spans if s)
        self.assertNotIn('step_domains',scored)
        self.assertNotIn('witness',scored)


if __name__=='__main__':unittest.main()
