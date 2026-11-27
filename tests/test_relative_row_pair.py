"""两组运行入口的来源/协议隔离，测试替身不作为试跑结果。"""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json

from scripts.run_r2_training_pilot import pipeline
from tableqa.core import ExecutionError
from tableqa.data import example
from tableqa.data import digest
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES, FOUR_TYPES_RELATIVE


class RelativePairTests(unittest.TestCase):
    def test_pipeline_dispatch_is_explicit_and_old_default_retained(self):
        _,_,old=pipeline({'method':'r2-real-train-pilot-v1'})
        _,_,new=pipeline({'method':'relative-rows-train-pilot-v1'})
        self.assertEqual(old.operation_protocol,FOUR_TYPES)
        self.assertEqual(new.operation_protocol,FOUR_TYPES_RELATIVE)
        self.assertEqual(old.max_repairs,new.max_repairs)
        with self.assertRaises(ValueError):pipeline({'method':'implicit-relative'})

    def test_each_arm_has_a_complete_shared_budget_cycle(self):
        s=example('wikitq','train','paired-fixture','synthetic',
                  ['Name'],[['Anchor'],['Next']],'Who is after Anchor?', ['Next'])
        for name in ['r2-real-train-pilot-v1','relative-rows-train-pilot-v1']:
            prepare,answer,cfg=pipeline({'method':name})
            if name.startswith('relative'):
                selection={'op':'Select_key_rows','mode':'relative','column':'c0','value':'Anchor','offset':1}
            else:
                selection={'op':'Select_key_rows','mode':'last','n':1}
            p=prepare(s,ReplayModel([{'operations':[selection,{'op':'Generate_key_rows_abstract'}]}]),cfg)
            q=answer(s,p,ReplayModel([{'answer':['Next']}]),cfg)
            self.assertEqual(q['status'],'ok')
            self.assertEqual(q['answer'],['Next'])
            self.assertLessEqual(len(p['generation_trace'])+len(q['generation_trace']),3)

    def test_report_requires_both_verifications_and_identical_models(self):
        from scripts.report_relative_row_pair import report
        with TemporaryDirectory() as tmp:
            root=Path(tmp);samples=[example('wikitq','train',str(i),str(i),['V'],[[i]],'Q',[str(i)]) for i in range(100)]
            proposals={}
            for arm,method in [('baseline','r2-real-train-pilot-v1'),('relative','relative-rows-train-pilot-v1')]:
                folder=root/arm;(folder/'weak-screen/wikitq/official').mkdir(parents=True)
                (folder/'results').mkdir()
                proposals[arm]={'method':method,'proposal_hash':arm,'models':{'model':'same'},
                    'model_files':{},'adapter_identities':{},'max_new_calls':300}
                verification={'records_replayed':100,'recorded_attempts':0,'proposal_hash':arm,
                              'groups':{'wikitq':{'attempted':100,'prepared':0,'weak_answer_matches':0}}}
                (folder/'verification.json').write_text(json.dumps(verification))
                scores={'scores':[{'id':s['id'],'score':0} for i,s in enumerate(samples)]}
                (folder/'weak-screen/wikitq/official/scores.json').write_text(json.dumps(scores))
                for i,s in enumerate(samples):
                    p={'status':'failed','generation_trace':[],'operation_chain':[]}
                    q={'status':'failed','generation_trace':[]}
                    (folder/'results'/f'{i:03d}.json').write_text(json.dumps({'sample_hash':digest(s),'preparation':p,'prediction':q}))
            def fake_inputs(folder):return proposals[folder.name],samples
            with patch('scripts.report_relative_row_pair.inputs',fake_inputs):
                proposals['relative']['models']={'model':'different'}
                with self.assertRaisesRegex(ValueError,'models'):report(root)
                proposals['relative']['models']={'model':'same'}
                (root/'relative/verification.json').write_text(json.dumps({'passed':True,'proposal_hash':'relative'}))
                with self.assertRaisesRegex(ValueError,'verifications'):report(root)
                verification={'records_replayed':100,'recorded_attempts':1,'proposal_hash':'relative',
                    'groups':{'wikitq':{'attempted':100,'prepared':0,'weak_answer_matches':0}}}
                (root/'relative/verification.json').write_text(json.dumps(verification))
                with self.assertRaisesRegex(ValueError,'totals'):report(root)
                verification['recorded_attempts']=0
                (root/'relative/verification.json').write_text(json.dumps(verification))
                result=report(root,'paired-report-v2.json')
                self.assertEqual(result['paired_weak_answer_score']['difference_b_minus_a'],0)
                self.assertFalse(result['automatic_expansion'])
                self.assertTrue((root/'paired-report-v2.json').exists())
                self.assertFalse((root/'paired-report.json').exists())
                # 同一真实验收契约也必须适用于标题组，而不是硬编码relative目录。
                import shutil
                shutil.copytree(root/'relative',root/'title')
                proposals['title']={**proposals['relative'],'method':'wikitq-page-title-train-pilot-v1'}
                title_result=report(root,candidate_arm='title')
                self.assertIn('title',title_result['counts'])
                self.assertNotIn('relative',title_result['counts'])


if __name__=='__main__':unittest.main()
