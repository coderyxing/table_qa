"""新来源选择不接受答案或长度；同内容改名表及既有QA表必须排除。"""
import unittest
from scripts.prepare_role_train_sources import select_ids, identity


class RoleSourceTests(unittest.TestCase):
    def test_whole_table_and_cell_bag_exclusion_precede_hash_selection(self):
        first={'headers':['A'],'rows':[[1],[2]]}
        renamed={'headers':['Renamed'],'rows':[[2],[1]]}
        fresh={'headers':['A'],'rows':[[3],[4]]}
        identities={t:identity(t,table) for t,table in [('old',first),('renamed',renamed),('fresh',fresh)]}
        blocked=[{'dataset':'tabfact','id':'old:0',**identity('old',first)}]
        selected,_=select_ids({'old':2,'renamed':2,'fresh':2},identities,blocked,count=2,seed='fixed')
        self.assertEqual(set(selected),{'fresh:0','fresh:1'})
        with self.assertRaises(ValueError):select_ids({'old':2,'renamed':2},identities,blocked,count=1,seed='fixed')
