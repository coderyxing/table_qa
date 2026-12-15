"""紧凑行域必须无损，不修复非法/未知行，也不把null转空集。"""
import unittest
from tableqa.row_domain_codec import encode,decode,transform


class RowDomainCodecTests(unittest.TestCase):
    def test_order_gaps_empty_null_and_source_validation(self):
        for rows in (None,[],['r0'],['r9','r8','r0'],[f'r{i}' for i in range(50)],['r0','r1','r8','r9']):
            self.assertEqual(decode(encode(rows,50),50),rows)
        for invalid in (['r01'],['r50'],['r1','r1'],{'ranges':[[0,3],[3,4]]},
                        {'ranges':[[False,3]]},{'ranges':[[4,2]]},{'ranges':[[0,50000]]},'all'):
            with self.assertRaises(ValueError):decode(invalid,50)

    def test_complete_declaration_round_trip_preserves_other_fields(self):
        value={'conditions':[{'role':'assertion'}],'unresolved':True,
               'domains':[{'input_rows':[f'r{i}' for i in range(30)],'output_rows':None}]}
        packed=transform(value,30)
        self.assertEqual(transform(packed,30,unpack=True),value)
        self.assertIsInstance(value['domains'][0]['input_rows'],list)
