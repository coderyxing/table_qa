"""内容别名不能跨训练／评测或开发／确认，选题不依赖答案。"""
import unittest
from scripts.prepare_hitab import select_groups


class HiTabSelectionTests(unittest.TestCase):
    def test_content_isolation_and_answer_independence(self):
        records=[{'id':str(i),'table_id':str(i),'answer':['secret']} for i in range(8)]
        tables={str(i):{'structure':str(i),'cell_bag':str(i)} for i in range(8)}
        tables['1']['cell_bag']='0'
        train=[{'table_id':'different-id','structure':'old','cell_bag':'0'}]
        a,b,audit=select_groups(records,tables,train,n=2)
        self.assertEqual(audit['excluded_dev_table_ids'],['0','1'])
        self.assertEqual(len({r['table_id'] for r in a+b}),4)
        changed=[{**r,'answer':['different']} for r in records[::-1]]
        aa,bb,_=select_groups(changed,tables,train,n=2)
        self.assertEqual([r['id'] for r in a+b],[r['id'] for r in aa+bb])
        with self.assertRaisesRegex(ValueError,'Insufficient'):select_groups(records,tables,train,n=4)
