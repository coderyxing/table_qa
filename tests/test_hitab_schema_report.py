"""报告契约：没有重放终态或计数不符不得产出分数，失败保留分母。"""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tableqa.data import digest
from scripts.report_hitab_schema import report,ARMS


class ReportTests(unittest.TestCase):
    def test_no_terminal_success_no_report(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'terminal.json').write_text(json.dumps({'phase':'failed','exit_code':1}))
            with self.assertRaises(ValueError):report(root)
            self.assertFalse((root/'paired-report.json').exists())

    def test_failures_count_and_forged_replay_totals_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);samples=[{'dataset':'hitab','id':str(i),'table_id':str(i),
                'table':{'headers':['x'],'rows':[[i]]},'reference':[1]} for i in range(100)]
            def save(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v))
            save(root/'terminal.json',{'phase':'hitab_schema_three_replayed','exit_code':0})
            protocol={'arm_proposals':{a:a for a in ARMS}};protocol['protocol_hash']=digest(protocol)
            save(root/'study-protocol.json',protocol)
            proposals={a:{'method':'hitab-schema-three-arm-train-pilot-v1','variant':a,'proposal_hash':a,
                'models':{},'model_files':{},'adapter_identities':{},'max_new_calls':300 if a=='original' else 400} for a in ARMS}
            for arm in ARMS:
                save(root/arm/'verification.json',{'records_replayed':100,'proposal_hash':arm,'recorded_attempts':100,
                    'groups':{'hitab':{'prepared':0,'weak_answer_matches':0}}})
                for i,s in enumerate(samples):
                    prep={'status':'failed','operations':[],'generation_trace':[{'response':None}],
                        'failure':{'code':'ContextLimitError'}}
                    q={'status':'failed','answer':None,'common_preparation_hash':digest(prep),'generation_trace':[],
                        'metrics':{'repairs':0,'input_context_overflow':1}}
                    save(root/arm/'results'/f'{i:03d}.json',{'sample_hash':digest(s),'preparation':prep,'prediction':q})
            class Scorer:
                def __init__(self,path):pass
                def verify_sources(self):pass
                def score(self,p,a,status):return 0.0
                def protocol(self):return {'fixture':True}
            with patch('scripts.report_hitab_schema.inputs',side_effect=lambda p:(proposals[p.name],samples)),patch('scripts.report_hitab_schema.OfficialHiTabScorer',Scorer):
                r=report(root)
                self.assertEqual(r['accuracy'],{a:0 for a in ARMS})
                self.assertEqual(r['actual_attempts'],300)
                self.assertEqual(r['paired']['original_vs_selected']['n_questions'],100)
                self.assertEqual(r['counts']['selected']['input_context_overflows'],100)
                (root/'paired-report.json').unlink()
                v=json.loads((root/'selected/verification.json').read_text());v['recorded_attempts']=99
                save(root/'selected/verification.json',v)
                with self.assertRaises(ValueError):report(root)
