"""节点三组统计必须有真终态、全量分母及一致的重放计数。"""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tableqa.data import digest
from scripts.report_hitab_nodes import report,ARMS


class NodeReportTests(unittest.TestCase):
    def test_missing_success_terminal_cannot_produce_score(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'terminal.json').write_text(json.dumps({'phase':'failed','exit_code':1}))
            with self.assertRaises(ValueError):report(root)
            self.assertFalse((root/'paired-report.json').exists())

    def test_failed100_stay_in_denominator_and_replay_count_cannot_be_forged(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def save(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value))
            samples=[{'dataset':'hitab','split':'train','id':str(i),'table_id':str(i),
                'table':{'headers':['x'],'rows':[[i]]},'reference':[1]} for i in range(100)]
            save(root/'terminal.json',{'phase':'hitab_left_node_three_replayed','exit_code':0})
            protocol={'arm_proposals':{a:a for a in ARMS},'max_attempts':1200};protocol['protocol_hash']=digest(protocol)
            save(root/'study-protocol.json',protocol)
            proposals={a:{'method':'hitab-left-node-train-study-v1','variant':a,'proposal_hash':a,
                'models':{},'model_files':{},'adapter_identities':{},'max_new_calls':400} for a in ARMS}
            for arm in ARMS:
                save(root/arm/'verification.json',{'records_replayed':100,'proposal_hash':arm,'recorded_attempts':100,
                    'groups':{'hitab':{'prepared':0,'weak_answer_matches':0}}})
                for i,s in enumerate(samples):
                    a={'status':'failed','trace':[],'generation_trace':[{'response':None}],
                        'metrics':{'model_seconds':1.,'input_tokens':None,'output_tokens':None}}
                    b={'dataset':'hitab','id':s['id'],'status':'failed','answer':None,'common_preparation_hash':digest(a),
                        'generation_trace':[],'initial_messages':None,'metrics':{'repairs':0,'input_context_overflow':1,
                        'qa':{'model_seconds':0.,'input_tokens':0,'output_tokens':0}}}
                    save(root/arm/'results'/f'{i:03d}.json',{'sample_hash':digest(s),'preparation':a,'prediction':b})
            class Scorer:
                def __init__(self,path):pass
                def verify_sources(self):pass
                def score(self,p,a,status):return 0.
                def protocol(self):return {'fixture':True}
            with patch('scripts.report_hitab_nodes.inputs',side_effect=lambda p:(proposals[p.name],samples)),patch('scripts.report_hitab_nodes.OfficialHiTabScorer',Scorer):
                result=report(root)
                self.assertEqual(result['actual_attempts'],300);self.assertEqual(result['failure_denominator'],100)
                self.assertEqual(result['accuracy'],{a:0 for a in ARMS})
                self.assertIsNone(result['counts']['nodes']['input_tokens'])
                self.assertEqual(result['counts']['nodes']['generation_backend_seconds'],100.)
                (root/'paired-report.json').unlink()
                v=json.loads((root/'nodes/verification.json').read_text());v['recorded_attempts']=99
                save(root/'nodes/verification.json',v)
                with self.assertRaises(ValueError):report(root)
