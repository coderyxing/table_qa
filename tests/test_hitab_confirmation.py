"""独立确认不能重用训练／开发表，也不能用同内容不同ID充数。"""
from copy import deepcopy
import unittest
from scripts.run_hitab_confirmation import isolation


def sample(uid,table,structure,content):
    return {'id':uid,'table_id':'hitab:'+table,
            '_source_fingerprints':{'structure':structure,'cell_bag':content}}


class HiTabConfirmationTests(unittest.TestCase):
    def test_isolated_frozen_sources_and_duplicate_or_alias_rejection(self):
        dev=[sample('dev','d','ds','dc')]
        rows=[sample('q1','one','s1','c1'),sample('q2','two','s2','c2')]
        train=[{'structure':'ts','cell_bag':'tc'}]
        self.assertEqual(isolation(rows,dev,train,{'t'})['train_and_development_overlap'],0)
        bad=deepcopy(rows);bad[1]['id']='q1'
        with self.assertRaisesRegex(ValueError,'Duplicate confirmation question'):isolation(bad,dev,train,{'t'})
        bad=deepcopy(rows);bad[1]['_source_fingerprints']['cell_bag']='c1'
        with self.assertRaisesRegex(ValueError,'Duplicate confirmation content'):isolation(bad,dev,train,{'t'})

    def test_train_and_development_content_overlap_rejected_without_relying_on_ids(self):
        rows=[sample('q1','new-id','s1','same-content')]
        with self.assertRaisesRegex(ValueError,'train content overlap'):
            isolation(rows,[],[{'structure':'other','cell_bag':'same-content'}],{'other-table'})
        with self.assertRaisesRegex(ValueError,'Development content overlap'):
            isolation(rows,[sample('other','another','different','same-content')],[],set())


if __name__=='__main__':unittest.main()
