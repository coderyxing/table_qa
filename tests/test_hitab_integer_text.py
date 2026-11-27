"""类型位图必须区分字符串零、数值零、空值与带格式的原始文本。"""
from copy import deepcopy
import unittest
from tableqa.hitab_integer_text import compact,restore


class HiTabIntegerTextTests(unittest.TestCase):
    def test_only_canonical_integer_strings_change_display_and_roundtrip_exact_types(self):
        row=['0',0,None,'',False,'-15','0015','-0','12.0','1,000','10%',10.0,'r2:c0']
        original={'state':{'columns':['c'+str(i) for i in range(len(row))], 'rows':[row]}}
        packed=compact(original,len(row))
        self.assertEqual(packed['integer_text_encoding']['masks']['state'],[(1<<0)|(1<<5)])
        self.assertIs(type(packed['state']['rows'][0][0]),int)
        self.assertEqual(restore(packed,len(row)),original)
        self.assertIs(type(restore(packed,len(row))['state']['rows'][0][0]),str)

    def test_masks_cannot_target_synthetic_columns_or_wrong_rows(self):
        original={'state':{'columns':['c0','c1'],'rows':[['12','[]']]}}
        packed=compact(original,1);bad=deepcopy(packed)
        bad['integer_text_encoding']['masks']['state']=[2]
        with self.assertRaisesRegex(ValueError,'non-original'):restore(bad,1)
        bad=deepcopy(packed);bad['integer_text_encoding']['masks']['state']=[]
        with self.assertRaisesRegex(ValueError,'alignment'):restore(bad,1)


if __name__=='__main__':unittest.main()
