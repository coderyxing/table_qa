"""配对训练审计保留重复来源语义；探针不允许隐式重试。"""
from copy import deepcopy
import unittest
from tableqa.models import ReplayModel
from scripts.run_readout_pair import exposure,probe_one


class ReadoutPairRuntimeTests(unittest.TestCase):
    def fixture(self):
        rows=[{'dataset':'wikitq','id':'a','record_exposures':512,'target_tokens':5000},
              {'dataset':'wikitq','id':'b','record_exposures':256,'target_tokens':2134}]
        return {'per_source':rows,'successful_microbatches':768,'optimizer_steps':48,'epoch':1},{'source_exposure':deepcopy(rows)}

    def test_repeat_exposure_matches_expected_counts_without_new_fake_sources(self):
        actual,budget=self.fixture();exposure(actual,budget)
        actual['per_source'][1]['id']='a'
        with self.assertRaises(ValueError):exposure(actual,budget)

    def test_actual_total_steps_and_per_source_counts_cannot_be_faked(self):
        original,budget=self.fixture()
        for field in ['optimizer_steps','successful_microbatches','epoch']:
            actual=deepcopy(original);actual[field]=0
            with self.assertRaises(ValueError):exposure(actual,budget)
        actual=deepcopy(original);actual['per_source'][0]['target_tokens']+=1
        with self.assertRaises(ValueError):exposure(actual,budget)

    def test_invalid_probe_answer_does_not_trigger_a_second_model_call(self):
        record={'messages':[{'role':'system','content':'Synthetic only'},{'role':'user','content':'{}'}]}
        result=probe_one(record,ReplayModel([{'answer':{'bad':'shape'}}]))
        self.assertEqual(result['status'],'failed');self.assertEqual(len(result['generation_trace']),1)
        self.assertEqual(result['metrics']['repairs'],0)

    def test_probe_uses_exact_frozen_messages_and_keeps_answer_type(self):
        record={'messages':[{'role':'system','content':'Synthetic only'},{'role':'user','content':'{}'}]}
        result=probe_one(record,ReplayModel([{'answer':['2. Synth'] }]))
        self.assertEqual(result['answer'],['2. Synth'])
        self.assertEqual(result['generation_trace'][0]['messages'],record['messages'])


if __name__=='__main__':unittest.main()
