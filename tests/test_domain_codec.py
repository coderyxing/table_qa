"""共享表示不允许借实际执行结果补齐；兼容完整见证、保持分组和原序。"""
from copy import deepcopy
import json
import unittest

from tableqa.domain_codec import VERSION,pack,unpack,expand_envelope
from tableqa.domain_supervision import envelope,verify_envelope,build_record,validate_record,plan_messages
from tableqa.domain_objective import target_parts,encode_episode
from tableqa.domain_pipeline import prepare,answer
from tableqa.models import ReplayModel
from tests.test_domain_supervision import fixture,OffsetTokenizer


class DomainCodecTests(unittest.TestCase):
    def test_complete_roundtrip_and_repeated_values_shared(self):
        sample,ops,_,_,_=fixture();full=envelope(sample,ops);wire=pack(full['step_domains'])
        self.assertEqual(unpack(wire,3),full['step_domains'])
        self.assertLess(len(wire['r']),4)
        self.assertEqual(verify_envelope(sample,expand_envelope({'operations':full['operations'],'step_domains':wire},3)),ops)

    def test_group_units_order_and_empty_global_count_survive(self):
        sample,_,_,_,_=fixture()
        ops=[{'op':'group_aggregate','by':['c0'],'aggregations':[{'fn':'count','as':'n'}]}, {'op':'abstract'}]
        full=envelope(sample,ops);self.assertEqual(unpack(pack(full['step_domains']),3),full['step_domains'])
        sample['table']['rows']=[]
        ops[0]['by']=[]
        full=envelope(sample,ops);decoded=unpack(pack(full['step_domains']),0)
        self.assertEqual(decoded,full['step_domains'])
        self.assertNotEqual(decoded[0]['witness']['input_units'],decoded[0]['witness']['output_units'])

    def test_bad_or_unknown_references_and_unused_values_rejected(self):
        sample,ops,_,_,_=fixture();wire=pack(envelope(sample,ops)['step_domains'])
        for bad_index in [True,-1,len(wire['r']),None,'0']:
            bad=deepcopy(wire);bad['s'][0][0]=bad_index
            with self.assertRaises(ValueError):unpack(bad,3)
        bad=deepcopy(wire);bad['r'].append(['r0'])
        with self.assertRaisesRegex(ValueError,'Unused'):unpack(bad,3)
        bad=deepcopy(wire);bad['r'][0]=None
        with self.assertRaisesRegex(ValueError,'Unknown'):unpack(bad,3)
        bad=deepcopy(wire);bad['u'][0]={'groups':[len(bad['r'])]}
        with self.assertRaises(ValueError):unpack(bad,3)

    def test_wrong_witness_is_not_repaired_from_execution(self):
        sample,ops,_,_,_=fixture();full=envelope(sample,ops);wire=pack(full['step_domains'])
        wire['r'][wire['s'][0][0]]=['r0']
        value={'operations':full['operations'],'step_domains':wire}
        with self.assertRaisesRegex(ValueError,'differ'):verify_envelope(sample,expand_envelope(value,3))

    def test_all_groups_target_masks_roundtrip_and_qa_is_unchanged(self):
        sample,ops,packet,reviews,cfg=fixture()
        for group in ['B0','B1','B2','B3','B4']:
            old=build_record(packet,reviews,cfg,group)
            new=build_record(packet,reviews,cfg,group,wire_format=VERSION)
            self.assertEqual(validate_record(new,cfg,[]),new)
            self.assertEqual(old['qa_messages'],new['qa_messages'])
            encoded=encode_episode(new,OffsetTokenizer())
            text,spans=target_parts(new)
            if group in ['B0','B1']:
                self.assertEqual(new['messages'],old['messages']);self.assertEqual(target_parts(old),(text,spans))
            else:
                self.assertEqual(expand_envelope(json.loads(text),3),envelope(sample,ops))
                self.assertTrue({1,2,3}<=set(encoded['positive']['parts']))
                self.assertTrue(all(p==1 for p,score in zip(encoded['positive']['parts'],encoded['positive']['score_mask']) if score))
            self.assertEqual(max(encoded['positive']['weights']),2 if group=='B4' else 1)

    def test_real_prepare_qa_and_reference_state_are_bound_to_format(self):
        sample,ops,_,_,cfg=fixture();full=envelope(sample,ops)
        value={'operations':full['operations'],'step_domains':pack(full['step_domains'])}
        prepared=prepare(sample,ReplayModel([value]),cfg,'B3',wire_format=VERSION)
        self.assertEqual(prepared['domain_audit']['status'],'matched')
        self.assertEqual(prepared['generation_trace'][0]['messages'],plan_messages(sample,cfg,'B3',wire_format=VERSION))
        with self.assertRaisesRegex(ValueError,'format differs'):answer(sample,prepared,ReplayModel([]),cfg,'B3')
        result=answer(sample,prepared,ReplayModel([{'answer':1}]),cfg,'B3',wire_format=VERSION)
        self.assertEqual(result['answer'],1)
        bad=deepcopy(value);bad['step_domains']['s'][0][0]=-1
        prepared=prepare(sample,ReplayModel([bad]),cfg,'B3',wire_format=VERSION)
        self.assertEqual(prepared['status'],'prepared')
        self.assertEqual(prepared['domain_audit']['status'],'warning')
        self.assertEqual(prepared['metrics']['repairs'],0)


if __name__=='__main__':unittest.main()
