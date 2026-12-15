"""新确认选题只看身份，训练/旧评测整表和内容别名不可混入。"""
import unittest
from scripts.prepare_hitab_schema_validation import choose


class SelectionTests(unittest.TestCase):
    def test_all_train_old_eval_and_content_aliases_excluded(self):
        records=[{'id':str(i),'table_id':str(i)} for i in range(10)]
        fps={str(i):{'structure':'s'+str(i),'cell_bag':'b'+str(i)} for i in range(10)}
        fps['4']['cell_bag']='b0';fps['5']['structure']='s1'
        ids,r=choose(records,fps,{'2'},{'3'},{'structure':{'s1'},'cell_bag':{'b0'}},{'0'},count=3)
        self.assertEqual(len(ids),3);self.assertTrue(set(ids)<={'6','7','8','9'})
        self.assertEqual(r['eligible_questions'],4)
        again,_=choose(records[::-1],fps,{'2'},{'3'},{'structure':{'s1'},'cell_bag':{'b0'}},{'0'},count=3)
        self.assertEqual(ids,again)

    def test_content_duplicates_cannot_fill_confirmation_tables(self):
        records=[{'id':'a','table_id':'a'},{'id':'b','table_id':'b'}]
        fps={tid:{'structure':tid,'cell_bag':'same'} for tid in ('a','b')}
        with self.assertRaises(ValueError):choose(records,fps,set(),set(),{'structure':set(),'cell_bag':set()},set(),count=2)
