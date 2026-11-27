"""官方答案只能作为S0目标，训练与推理的公共消息必须逐字相同。"""
import json
import unittest
from copy import deepcopy
from tests import test_hitab as fixtures
from tableqa.hitab_pipeline import qa_messages
from tableqa.hitab_training import official_qa_record
from tableqa.row_abstracts import source_rows
from tableqa.core import TableState
from tableqa.inference import public
from scripts.run_accuracy_study import cfg
from tableqa.training import prepare_training_data


class HiTabTrainingTests(unittest.TestCase):
    def test_target_isolated_and_prompt_exactly_matches_full_table_inference(self):
        sample=fixtures.HiTabAdapterTests().sample();sample['split']='train'
        record=official_qa_record(sample,cfg())
        rows=source_rows(public(sample),TableState.from_table(sample['table']),[])
        self.assertEqual(record['messages'],qa_messages(sample,rows))
        self.assertEqual(json.loads(record['target']),{'answer':['ANSWER_SECRET']})
        self.assertFalse(record['teacher_chain_supervision'])
        for secret in ['ANSWER_SECRET','TARGET_SECRET','[ANSWER]']:
            self.assertNotIn(secret,str(record['messages']))

    def test_dev_and_non_hitab_records_rejected(self):
        sample=fixtures.HiTabAdapterTests().sample();sample['split']='validation'
        with self.assertRaisesRegex(ValueError,'train sources only'):official_qa_record(sample,cfg())
        sample.update(split='train',dataset='wikitq')
        with self.assertRaisesRegex(ValueError,'train sources only'):official_qa_record(sample,cfg())

    def test_training_boundary_rejects_mixed_or_misbound_official_supervision(self):
        sample=fixtures.HiTabAdapterTests().sample();sample['split']='train'
        record=official_qa_record(sample,cfg())
        config={'training_method_hash':record['training_method_hash']}
        with self.assertRaisesRegex(ValueError,'method identity'):
            prepare_training_data({},[record],None)
        for change in [{'split':'validation'},{'dataset':'wikitq'},{'teacher_chain_supervision':True},
                       {'model_summaries':True},{'stage':'plan'},{'group':'S1'}]:
            row={**deepcopy(record),**change}
            with self.assertRaisesRegex(ValueError,'train-only S0'):
                prepare_training_data(config,[row],None)
        legacy=dict(record,research_method='old-summary')
        with self.assertRaisesRegex(ValueError,'cannot mix'):
            prepare_training_data(config,[record,legacy],None)


if __name__=='__main__':unittest.main()
