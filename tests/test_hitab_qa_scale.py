"""实际曝光验收不能把重复来源、少训步数或错token总数当成完成。"""
from copy import deepcopy
import unittest
from scripts.run_hitab_qa_scale import check_exposure


class HiTabScaleAuditTests(unittest.TestCase):
    def fixture(self):
        budget={'source_exposure':[{'id':'a','target_tokens':3},{'id':'b','target_tokens':5}]}
        actual={'successful_microbatches':4,'optimizer_steps':2,'epoch':2,
                'per_source':[{'id':'a','target_tokens':6,'record_exposures':2},
                              {'id':'b','target_tokens':10,'record_exposures':2}]}
        return budget,actual

    def test_complete_actual_exposure_is_accepted(self):
        budget,actual=self.fixture();check_exposure(actual,budget,2,2)

    def test_duplicate_or_missing_source_cannot_be_hidden_by_total_tokens(self):
        budget,actual=self.fixture()
        actual['per_source'][1]['id']='a'
        with self.assertRaises(ValueError):check_exposure(actual,budget,2,2)

    def test_changed_per_source_tokens_or_exposures_are_rejected(self):
        budget,original=self.fixture()
        for field,value in [('target_tokens',7),('record_exposures',1)]:
            actual=deepcopy(original);actual['per_source'][0][field]=value
            with self.assertRaises(ValueError):check_exposure(actual,budget,2,2)

    def test_incomplete_epoch_steps_or_microbatches_are_rejected(self):
        budget,original=self.fixture()
        for field,value in [('epoch',1),('optimizer_steps',1),('successful_microbatches',3)]:
            actual=deepcopy(original);actual[field]=value
            with self.assertRaises(ValueError):check_exposure(actual,budget,2,2)


if __name__=='__main__':unittest.main()
