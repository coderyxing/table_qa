"""统计完成不判答对，未知成本不当零，盲审不得泄露方法与未签认结论。"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from tableqa.data import digest
from scripts.analyze_row_structure_pair import summarize,blind_cases,main


def fixture():
    sample={'id':'PRIVATE_SOURCE','question':'What is the value?','title':'Example',
            'table':{'headers':['Value'],'rows':[['7']]},'reference':'PRIVATE_REFERENCE'}
    sources=[{'public_sample':sample}]
    proposal={'arm_methods':{'component':{'method':'PRIVATE_CONTROL'},'row_structure':{'method':'PRIVATE_CANDIDATE'}},
              'feedback_version':'v2'}
    records={}
    for arm in proposal['arm_methods']:
        record={'id':sample['id'],'sample_hash':digest(sample),'arm':arm,'plan_variant':arm,
                'method':proposal['arm_methods'][arm],'feedback_version':'v2','status':'ok','answer':'Seven.',
                'failure':None,'execution_trace':[{'after':{'abstracts_ready':True}}],
                'generation_trace':[{'phase':'qa','messages':[{'content':'system'},{'content':json.dumps({'evidence':{'rows':[]}})}]}],
                'metrics':{'model_calls':2,'repairs':0,'input_tokens':None,'output_tokens':None,'model_seconds':1.}}
        records[arm]=[record]
    return sources,records,proposal


class RowPairAnalysisTests(unittest.TestCase):
    def test_changed_answers_and_empty_evidence_are_not_accuracy(self):
        sources,records,proposal=fixture();records['row_structure'][0]['answer']='Different.'
        result=summarize(sources,records,proposal)
        self.assertEqual(result['both_complete_answer_text_changes'],1)
        self.assertEqual(result['qa_completion_transitions'],{'both_qa_complete':1})
        self.assertEqual(result['arms']['component']['qa_empty_evidence_questions'],1)
        self.assertIsNone(result['arms']['component']['answer_accuracy'])
        self.assertIsNone(result['arms']['component']['costs']['input_tokens'])
        self.assertFalse(result['accuracy_improvement_proven'])

    def test_no_qa_call_is_not_counted_as_empty_qa_evidence(self):
        sources,records,proposal=fixture();r=records['row_structure'][0]
        r.update(status='failed',answer=None,failure={'type':'ContextLimitError','message':'too long'},generation_trace=[])
        result=summarize(sources,records,proposal)
        self.assertEqual(result['arms']['row_structure']['qa_called_questions'],0)
        self.assertEqual(result['arms']['row_structure']['qa_empty_evidence_questions'],0)
        self.assertEqual(result['qa_completion_transitions'],{'control_only_qa_complete':1})

    def test_missing_failed_question_and_mixed_feedback_are_rejected(self):
        sources,records,proposal=fixture()
        missing=deepcopy(records);missing['row_structure']=[]
        with self.assertRaises(ValueError):summarize(sources,missing,proposal)
        records['row_structure'][0]['feedback_version']='old'
        with self.assertRaises(ValueError):summarize(sources,records,proposal)

    def test_public_review_is_method_hidden_and_unsigned(self):
        cases,labels,private=blind_cases(*fixture())
        self.assertNotIn('PRIVATE_',json.dumps([cases,labels]))
        self.assertIn('PRIVATE_SOURCE',json.dumps(private))
        self.assertIsNone(labels[0]['human_reviewer'])
        self.assertFalse(labels[0]['review_complete'])
        self.assertIsNone(labels[0]['A']['answer_supported'])

    def test_failed_answer_stays_as_null_in_review_and_is_not_approved(self):
        sources,records,proposal=fixture()
        records['row_structure'][0].update(status='failed',answer=None,generation_trace=[],execution_trace=[],
                                          failure={'type':'ExecutionError','message':'invalid plan'})
        cases,labels,private=blind_cases(sources,records,proposal)
        self.assertEqual(len(cases),1)
        self.assertEqual(sum(cases[0][name]['answer'] is None for name in ['A','B']),1)
        self.assertFalse(labels[0]['review_complete'])
        self.assertTrue(any(private[0][name]['status']=='failed' for name in ['A','B']))

    def test_changed_record_after_replay_is_rejected_before_writing_report(self):
        one_source,one_records,proposal=fixture();proposal['proposal_hash']='unit-test-proposal'
        sources=[];records={arm:[] for arm in one_records}
        for i in range(20):
            source=deepcopy(one_source[0]);source['public_sample']['id']=f'synthetic-{i}'
            sources.append(source)
            for arm in records:
                record=deepcopy(one_records[arm][0]);record['id']=source['public_sample']['id']
                record['sample_hash']=digest(source['public_sample']);records[arm].append(record)
        replay={'records':40,'proposal_hash':proposal['proposal_hash'],
                'arms':{arm:{'complete_replay':True} for arm in records},
                'record_hashes':{arm:[digest(r) for r in rows] for arm,rows in records.items()}}
        records['row_structure'][0]['answer']='Changed after verification'
        parent=Path(__file__).resolve().parents[1]/'runs/test-temp';parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as temp:
            root=Path(temp).resolve();self.assertTrue(root.is_relative_to(parent.resolve()))
            def save(path,value):
                path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value),encoding='utf-8')
            save(root/'proposal.json',proposal);save(root/'public-samples.json',sources)
            save(root/'cpu-smoke/verification.json',replay)
            for arm,rows in records.items():
                for i,record in enumerate(rows):save(root/'cpu-smoke'/arm/f'{i:02d}.json',record)
            with self.assertRaisesRegex(ValueError,'Records differ from independently replayed data'):
                main(SimpleNamespace(root=root,synthetic=True))
            self.assertFalse((root/'analysis-preview').exists())


if __name__=='__main__':unittest.main()
