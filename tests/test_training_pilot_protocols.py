"""训练侧对照每个目录固定一种协议；旧R2与行ID新能力不得悄悄混用。"""
import unittest
from tableqa.data import example
from tableqa.models import ReplayModel
from tableqa.operation_language import FOUR_TYPES, FOUR_TYPES_ROW_IDS
from scripts.run_r2_training_pilot import pipeline


class TrainingPilotProtocolTests(unittest.TestCase):
    def test_original_factory_retains_v2_plan_and_qa(self):
        prepare, answer, cfg = pipeline({'method': 'r2-real-train-pilot-v1'})
        self.assertEqual(cfg.operation_protocol, FOUR_TYPES)
        sample = example('wikitq', 'train', 's', 't', ['Name'], [['A']], 'Which name?', ['A'])
        plan = prepare(sample, ReplayModel([{'operations': [{'op': 'Generate_key_rows_abstract'}]}]), cfg)
        pred = answer(sample, plan, ReplayModel([{'answer': ['A']}]), cfg)
        self.assertEqual(pred['preset'], 'R2')
        self.assertEqual(pred['answer'], ['A'])

    def test_row_protocol_factory_has_actual_new_decoder_and_same_answer_type(self):
        prepare, answer, cfg = pipeline({'method': 'explicit-rows-train-pilot-v1'})
        self.assertEqual(cfg.operation_protocol, FOUR_TYPES_ROW_IDS)
        sample = example('wikitq', 'train', 's', 't', ['Name'], [['A'], ['B']], 'Which name?', ['B'])
        plan = prepare(sample, ReplayModel([{'operations': [
            {'op': 'Select_key_rows', 'mode': 'rows', 'row_ids': ['r1']},
            {'op': 'Generate_key_rows_abstract'}]}]), cfg)
        pred = answer(sample, plan, ReplayModel([{'answer': ['B']}]), cfg)
        self.assertEqual(plan['trace'][0]['after']['row_ids'], ['r1'])
        self.assertEqual(pred['answer'], ['B'])

    def test_unknown_method_is_not_silently_treated_as_r2(self):
        with self.assertRaises(ValueError):
            pipeline({'method': 'misspelled-method'})


if __name__ == '__main__':
    unittest.main()
