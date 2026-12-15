"""审核包到五组监督记录的整条CLI路径；全部身份仅为合成测试fixture。"""
import contextlib
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from tableqa.data import read_jsonl,write_jsonl
from tableqa.domain_supervision import CHECKS,build_record,make_packet,review_template,GROUPS
from tableqa.domain_training import prepare_data,common_sources
from scripts.run_domain_supervision import packets,build,checked
from tests.test_domain_supervision import fixture,OffsetTokenizer


class DomainWorkflowTests(unittest.TestCase):
    def make(self,root,approved=False,config=Path('configs/domain_contrastive_sft_v1.json')):
        sample,operations,_,_,_=fixture();episodes=[];official=[]
        for i in range(100):
            s=deepcopy(sample);s['id']=f'synthetic-{i}'
            official.append(s);episodes.append({'sample':s,'operations':operations,
                                               'conditions':[{'id':'years','quote':'2001 and 2002'}]})
        blocked=deepcopy(sample);blocked.update(id='heldout',table_id='heldout',split='validation')
        blocked['table']['rows']=[['2003','Z']]
        write_jsonl(root/'episodes.jsonl',episodes);write_jsonl(root/'official.jsonl',official);write_jsonl(root/'blocked.jsonl',[blocked])
        target=root/'packet'
        with contextlib.redirect_stdout(io.StringIO()):
            packets(SimpleNamespace(root=target,episodes=root/'episodes.jsonl',blocked=root/'blocked.jsonl',
                                    official_train=root/'official.jsonl',attempts=100,pilot_root=None))
        if approved:
            for side in ['A','B']:
                rows=read_jsonl(target/f'reviewer-{side}.jsonl')
                for r in rows:
                    r.update(reviewer_id='SYNTHETIC_FIXTURE_'+side,reviewer_type='human',checks=dict.fromkeys(CHECKS,True))
                    r['negative_invalid']=dict.fromkeys(r['negative_invalid'],True)
                write_jsonl(target/f'reviewer-{side}.jsonl',rows)
        with contextlib.redirect_stdout(io.StringIO()):
            build(SimpleNamespace(root=target,config=config))
        return target/'training-data'

    def test_unknown_reviews_do_not_create_training_approval(self):
        with tempfile.TemporaryDirectory() as name:
            root=self.make(Path(name))
            protocol=json.loads((root/'protocol.json').read_text(encoding='utf-8'))
            self.assertFalse(protocol['training_ready'])
            self.assertEqual(protocol['approved_pairs'],0)
            self.assertEqual(read_jsonl(root/'B0.jsonl'),[])

    def test_five_group_same_sources_encoding_and_frozen_tamper(self):
        _,_,_,_,cfg=fixture()
        with tempfile.TemporaryDirectory() as name:
            root=self.make(Path(name),True);keys=[]
            for group in ['B0','B1','B2','B3','B4']:
                p,_,records,blocked=checked(root,group)
                self.assertTrue(p['training_ready'])
                keys.append([r['sample']['id'] for r in records])
                episodes,budget=prepare_data(records,cfg,OffsetTokenizer(),blocked)
                self.assertEqual(budget['episodes_per_epoch'],112)
                self.assertEqual(budget['retained_unique_sources'],100)
                self.assertEqual(budget['negative_target_tokens']>0,group in ['B1','B3','B4'])
            self.assertTrue(all(k==keys[0] for k in keys))
            (root/'B0.jsonl').write_text('tampered')
            with self.assertRaisesRegex(ValueError,'records changed'):checked(root,'B0')

    def test_budget_keeps_whole_optimizer_batches_and_duplicate_source_rejected(self):
        sample,_,packet,reviews,cfg=fixture();record=build_record(packet,reviews,cfg,'B1')
        blocked=deepcopy(sample);blocked.update(id='b',table_id='b',split='validation');blocked['table']['rows']=[['1900','Z']]
        with self.assertRaisesRegex(ValueError,'Duplicate'):prepare_data([record,record],cfg,OffsetTokenizer(),[blocked])
        episodes,stats=prepare_data([record],cfg,OffsetTokenizer(),[blocked])
        self.assertEqual(len(episodes),16)
        with self.assertRaisesRegex(ValueError,'whole optimizer batch'):
            prepare_data([record],cfg,OffsetTokenizer(),[blocked],supervised_token_budget=stats['positive_target_tokens']-1)

    def test_common_budget_intersection_filters_baseline_too(self):
        sample,ops,packet,reviews,cfg=fixture();matrix={g:[build_record(packet,reviews,cfg,g)] for g in GROUPS}
        s=deepcopy(sample);s.update(id='synthetic-long',question=sample['question']+' budget-marker')
        p=make_packet(s,ops,[{'id':'years','quote':'2001 and 2002'}]);rs=[]
        for side in ['A','B']:
            r=review_template(p);r.update(reviewer_id='SYNTHETIC_FIXTURE_'+side,reviewer_type='human',checks=dict.fromkeys(CHECKS,True))
            r['negative_invalid']=dict.fromkeys(r['negative_invalid'],True);rs.append(r)
        for g in GROUPS:matrix[g].append(build_record(p,rs,cfg,g))
        class BudgetTokenizer(OffsetTokenizer):
            def encode(self,text,**kwargs):
                if 'budget-marker' in text and 'Return exactly operations and step_domains' in text:return [2]*4000
                return super().encode(text,**kwargs)
        blocked=deepcopy(sample);blocked.update(id='b',table_id='b',split='validation');blocked['table']['rows']=[['1900','Z']]
        filtered,proof=common_sources(matrix,cfg,BudgetTokenizer(),[blocked],100)
        self.assertEqual(proof['common_fit_sources'],1)
        self.assertFalse(proof['common_source_gate_passed'])
        self.assertTrue(all(len(rows)==1 and rows[0]['sample']['id']==sample['id'] for rows in filtered.values()))

    def test_reference_config_builds_a_separate_valid_five_group_matrix(self):
        from tableqa.domain_codec import VERSION
        from tableqa.domain_objective import target_parts
        _,_,_,_,cfg=fixture()
        with tempfile.TemporaryDirectory() as name:
            root=self.make(Path(name),True,Path('configs/domain_contrastive_sft_refs_v1.json'))
            matrix={}
            for group in ['B0','B1','B2','B3','B4']:
                p,config,records,blocked=checked(root,group)
                self.assertEqual(p['domain_wire_format'],VERSION)
                self.assertEqual(config['domain_wire_format'],VERSION)
                self.assertTrue(all(r['domain_wire_format']==VERSION for r in records))
                if group in ['B2','B3','B4']:
                    text,_=target_parts(records[0]);self.assertEqual(json.loads(text)['step_domains']['codec'],VERSION)
                matrix[group]=records
            filtered,proof=common_sources(matrix,cfg,OffsetTokenizer(),blocked,100)
            self.assertTrue(proof['common_source_gate_passed'])
            self.assertTrue(all(len(rows)==100 for rows in filtered.values()))


if __name__=='__main__':unittest.main()
