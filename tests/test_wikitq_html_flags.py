"""旁路公开图标的对齐和失败边界；合成注册表不冒充真实来源证明。"""
import hashlib
import unittest
from copy import deepcopy
from tableqa.data import example
from tableqa.wikitq_context import OFFICIAL_REPOSITORY,OFFICIAL_COMMIT
from tableqa.wikitq_html_flags import extract_flag_annotations


class HTMLFlagTests(unittest.TestCase):
    def fixture(self,html=None):
        s=example('wikitq','train','fixture','csv/203-csv/1.csv',['Name'],[['A B']],'Q',['GOLD'])
        raw=(html or '<table><tr><th>Name</th></tr><tr><td><img src="Flag_of_X.svg" alt="Country X"/>A\n B</td></tr></table>').encode()
        blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        return s,raw,{'repository':OFFICIAL_REPOSITORY,'commit':OFFICIAL_COMMIT,'files':{'csv/203-csv/1.html':blob}}

    def test_aligned_annotation_preserves_source_and_has_no_model_enablement(self):
        s,raw,r=self.fixture();before=deepcopy(s);out=extract_flag_annotations(s,raw,r)
        self.assertEqual(out['annotations'],[{'row_id':'r0','column':'c0','alt':'Country X'}])
        self.assertEqual(s,before);self.assertFalse(out['inference_enabled'])
        self.assertNotIn('GOLD',str(out))

    def test_wrong_blob_and_cell_values_rejected(self):
        s,raw,r=self.fixture()
        with self.assertRaises(ValueError):extract_flag_annotations(s,raw+b' ',r)
        s['table']['rows'][0][0]='A C'
        with self.assertRaises(ValueError):extract_flag_annotations(s,raw,r)

    def test_unsupported_merge_nested_table_and_missing_alt_rejected(self):
        for html in ['<table><tr><th colspan="2">Name</th></tr></table>',
                     '<table><tr><td><table></table></td></tr></table>',
                     '<table><tr><th>Name</th></tr><tr><td><img src="Flag_of_X.svg"/>A B</td></tr></table>']:
            s,raw,r=self.fixture(html)
            with self.assertRaises(ValueError):extract_flag_annotations(s,raw,r)

    def test_shape_and_incomplete_html_rejected(self):
        for html in ['<table><tr><th>Name</th></tr></table>', '<table><tr><td>Name']:
            s,raw,r=self.fixture(html)
            with self.assertRaises(ValueError):extract_flag_annotations(s,raw,r)
