"""固定QA范围和授权先验；路由只由提示一致性与合法性决定。"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import run_fixed_context_qa as runner
from tableqa.data import digest
from tableqa.r2_policy_messages import qa_messages
from tests.test_component_context import sample, plan


def fixtures():
    sources=[];records=[]
    operations=[{'op':'Generate_key_rows_abstract'}]
    for i in range(20):
        s=sample();s['id']=f'fixture-{i}'
        q,_=qa_messages(s,operations,'source_rows')
        sources.append({'public_sample':s,'source_sample_hash':digest(s)})
        records.append({'id':s['id'],'sample_hash':digest(s),'status':'ok','answer':'Synthetic old answer.',
            'failure':None,'operations':operations,'generation_trace':[
                {'phase':'plan','response':{'text':json.dumps({'operations':operations})}},
                {'phase':'qa','messages':q,'response':{'text':'{"answer":"Synthetic old answer."}'}}]})
    return sources,records


class FixedContextRunnerTests(unittest.TestCase):
    def test_answer_wording_cannot_select_a_better_path(self):
        sources,records=fixtures()
        a=runner.build_cases(sources,records)
        records[0]['answer']='A completely different answer.'
        b=runner.build_cases(sources,records)
        self.assertEqual([c['action'] for c in a],['reuse_qa']*20)
        self.assertEqual([c['action'] for c in a],[c['action'] for c in b])
        self.assertEqual([c['expected_messages'] for c in a],[c['expected_messages'] for c in b])

    def test_recorded_teacher_repair_is_not_reset_for_new_qa(self):
        sources,records=fixtures();s=sources[0]['public_sample']
        q,_=qa_messages(s,plan(),'result_only')
        records[0]['operations']=plan()
        records[0]['generation_trace']=[{'phase':'plan','response':{'text':'{}'}},
            {'phase':'plan','response':{'text':json.dumps({'operations':plan()})}},
            {'phase':'qa','messages':q,'response':{'text':'{"answer":"Synthetic."}'}}]
        first=runner.build_cases(sources,records)[0]
        self.assertEqual(first['action'],'new_qa')
        self.assertEqual(first['selected_attempt'],1)
        self.assertEqual(first['max_new_qa_calls'],1)

    def test_missing_bound_authorization_stops_before_gpu(self):
        with patch.object(runner,'load',return_value={'approved':True}), \
             patch.object(runner,'common') as common, \
             patch.object(runner.subprocess,'check_output') as gpu:
            with self.assertRaisesRegex(ValueError,'authorization'):
                runner.run(Path('.'))
            common.assert_not_called();gpu.assert_not_called()

    def test_changed_helper_bytes_stop_before_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp).resolve()
            (root/'pilot_common.py').write_text('raise AssertionError("must not execute")',encoding='utf-8')
            manifest={'pilot_common.py':'0'*64}
            runner.save(root/'input-manifest.json',manifest)
            runner.save(root/'freeze.json',{'input_manifest_hash':digest(manifest)})
            with patch.object(runner.runpy,'run_path') as imported:
                with self.assertRaisesRegex(ValueError,'Frozen input changed'):
                    runner.common(root)
                imported.assert_not_called()

    def test_contract_uses_latest_matching_qa_as_baseline_without_answer_selection(self):
        sources,records=fixtures();s=sources[0]['public_sample']
        old,_=qa_messages(s,plan(),'result_only');latest,_=qa_messages(s,plan(),'source_rows')
        records[0].update(operations=plan(),generation_trace=[
            {'phase':'plan','response':{'text':json.dumps({'operations':plan()})}},
            {'phase':'qa','messages':old,'response':{'text':'{"answer":"Old."}'}}])
        baseline=[{'id':r['id'],'upstream_record_hash':digest(r),'action':'reuse_qa',
                   'status':r['status'],'answer':r['answer'],'failure':r['failure']} for r in records]
        baseline[0].update(action='new_qa',operations=plan(),answer='Latest verified answer.',
            qa_generation_trace=[{'phase':'qa','messages':latest,'response':{'text':'{"answer":"Latest verified answer."}'}}])
        first=runner.build_cases(sources,records,'r2_scope_contract',baseline)[0]
        self.assertEqual(first['old_answer'],'Latest verified answer.')
        self.assertEqual(first['baseline_qa_record_hash'],digest(baseline[0]))
        self.assertEqual(first['action'],'new_qa')
        baseline[0]['answer']='Different wording cannot choose a better branch.'
        changed=runner.build_cases(sources,records,'r2_scope_contract',baseline)[0]
        self.assertEqual(first['action'],changed['action'])
        self.assertEqual(first['expected_messages'],changed['expected_messages'])

    def test_wrong_teacher_source_in_latest_baseline_is_rejected(self):
        sources,records=fixtures()
        baseline=[{'id':r['id'],'upstream_record_hash':digest(r),'action':'reuse_qa',
                   'status':r['status'],'answer':r['answer'],'failure':r['failure']} for r in records]
        baseline[0]['upstream_record_hash']='not-this-teacher-output'
        with self.assertRaisesRegex(ValueError,'same recorded teacher input'):
            runner.build_cases(sources,records,'r2_scope_contract',baseline)


if __name__=='__main__':
    unittest.main()
