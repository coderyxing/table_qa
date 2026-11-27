"""候选消息隔离、实际重放与分量标签保留。"""
from copy import deepcopy
import json
import unittest
from tableqa.component_messages import plan_messages, qa_messages, method_spec
from tableqa.core import ExecutionError
from tests.test_component_chain import chain


def sample():
    return {'id':'synthetic','dataset':'fetaqa','task':'freeform','title':'Example',
            'question':'What is the record for the displayed A and B seasons?',
            'table':{'headers':['Season','Record','Note'],'rows':[['A','8–3','x'],['B','11–4','y'],['Total','19–7','z']]}}


class ComponentMessageTests(unittest.TestCase):
    def test_hidden_labels_never_change_plan_or_qa(self):
        original=sample();dirty=deepcopy(original)
        dirty.update(reference='HIDDEN_REFERENCE_SENTINEL',highlighted_cells=[[99,99]],
                     answer_formulas='SECRET_FORMULA',split='test',human_labels={'answer':'SECRET_REVIEW'})
        self.assertEqual(plan_messages(original),plan_messages(dirty))
        self.assertEqual(qa_messages(original,chain()),qa_messages(dirty,chain()))
        self.assertNotIn('SECRET',json.dumps(qa_messages(dirty,chain())[0]))

    def test_actual_result_and_component_roles_reach_qa(self):
        messages,trace=qa_messages(sample(),chain())
        payload=json.loads(messages[1]['content'])
        self.assertEqual(payload['evidence']['rows'][0]['values'],[19,7])
        self.assertEqual([c['component']['label'] for c in payload['computations']],['wins','losses'])
        self.assertTrue(all(c['input_row_ids']==['r0','r1'] for c in payload['computations']))
        self.assertEqual(payload['range_correctness'],'not_proven')
        self.assertEqual(len(trace),4)

    def test_corrupt_source_is_replayed_and_rejected_instead_of_trusting_cache(self):
        broken=sample();broken['table']['rows'][1][1]='N/A'
        with self.assertRaises(ExecutionError):qa_messages(broken,chain())

    def test_prompt_identity_is_deterministic_and_explicit(self):
        self.assertEqual(method_spec(),method_spec())
        self.assertIn('component',plan_messages(sample())[0]['content'])
        self.assertIn('No required execution-feedback',plan_messages(sample())[0]['content'])
        self.assertNotIn('A separate row-description stage',plan_messages(sample())[0]['content'])
        self.assertIn('directly to QA',plan_messages(sample())[0]['content'])


if __name__=='__main__':unittest.main()
