"""错误分类必须互斥全覆盖，未知QA失败不能悄悄合并。"""
import unittest
from scripts.report_p0_evidence import error_partition

class P0EvidenceTests(unittest.TestCase):
    def row(self):
        return {'n':100,'correct':28,'prepared':67,'qa_success':64,
                'preparation_failures':{'input_context_limit':21,'numeric_parse_or_type':12},
                'qa_failures_after_preparation':{'qa_schema':2,'invalid_json':1},
                'empty_result':{'n':10,'correct':0,'qa_failed':0}}
    def test_full_partition(self):
        self.assertEqual(list(error_partition(self.row()).values()),[28,21,12,3,10,26])
    def test_unclassified_failure_and_bad_total_rejected(self):
        r=self.row();r['qa_failures_after_preparation']['new_failure']=1
        with self.assertRaises(ValueError):error_partition(r)
        r=self.row();r['n']=99
        with self.assertRaises(ValueError):error_partition(r)
