"""完整分母、未知与3584边界；摘要不等于重新分词原表。"""
from copy import deepcopy
import unittest

from scripts.report_chapter4_complete_lengths import summarize


class CompleteLengthReportTests(unittest.TestCase):
    def fixtures(self):
        samples=[{'id':str(i),'table_id':'same_table'} for i in range(3)]
        records=[]
        for i,n in enumerate((3584,3585,None)):
            proof=None if n is None else {'input_tokens':n,'input_ids_uint32_le_sha256':'a'*64,
                'messages':[{'role':role,'content_sha256':'b'*64} for role in ('system','user')]}
            records.append({'source_index':i,**samples[i],'complete_input_tokens':n,
                'length_group':'unknown' if n is None else 'short' if n<=3584 else 'long',
                'error':'MemoryError' if n is None else None,'actual_template_calls':1,'proof':proof})
        return samples,records

    def test_boundary_and_unknown_all_in_denominator(self):
        result=summarize(*self.fixtures())
        self.assertEqual(result['counts'],{'short':1,'long':1,'unknown':1})
        self.assertEqual(result['sources'],3)
        self.assertFalse(result['all_lengths_known'])
        self.assertFalse(result['local_full_table_tokenization'])

    def test_duplicate_missing_wrong_classification_rejected(self):
        samples,records=self.fixtures()
        for changed in (records[:-1],records+[records[0]]):
            with self.assertRaises(ValueError):summarize(samples,changed)
        changed=deepcopy(records);changed[0]['length_group']='long'
        with self.assertRaises(ValueError):summarize(samples,changed)
        changed=deepcopy(records);changed[2]['length_group']='long'
        with self.assertRaises(ValueError):summarize(samples,changed)
