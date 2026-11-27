"""新题选择的来源隔离与答案无关性，不调用模型。"""
import unittest
from copy import deepcopy

from tableqa.data import example
from tableqa.fresh_training_sources import select_sources


def sample(i):
    return example('wikitq','train',str(i),'table-'+str(i),['Name','Value'],
                   [[str(i),i]],'arbitrary question', [str(i)])


class FreshSourcesTests(unittest.TestCase):
    def test_order_and_answers_do_not_select_sources(self):
        pool=[sample(i) for i in range(20)]
        a,_=select_sources(pool,[],count=7,seed='frozen')
        changed=deepcopy(pool[::-1])
        for s in changed:s.update(reference=['different'],question='next after?')
        b,report=select_sources(changed,[],count=7,seed='frozen')
        self.assertEqual([s['id'] for s in a],[s['id'] for s in b])
        self.assertFalse(report['official_source_authenticity_verified_here'])

    def test_same_table_id_or_content_or_renamed_columns_excluded(self):
        blocked=sample(0)
        variants=[]
        for i in range(1,4):
            s=sample(i)
            if i==1:s['table_id']=blocked['table_id']
            if i==2:s['table']=deepcopy(blocked['table'])
            if i==3:s['table']={'headers':['renamed','also renamed'], 'rows':[[0,'0']]}
            variants.append(s)
        chosen,r=select_sources(variants+[sample(10)],[blocked],count=1,seed='frozen')
        self.assertEqual(chosen[0]['id'],'10')
        self.assertEqual(r['eligible_count'],1)

    def test_invalid_pool_duplicate_and_insufficient_sources_fail(self):
        with self.assertRaises(ValueError):select_sources([sample(1),sample(1)],[],count=1,seed='a')
        s=sample(2);s['split']='validation'
        with self.assertRaises(ValueError):select_sources([s],[],count=1,seed='a')
        with self.assertRaises(ValueError):select_sources([sample(1)],[sample(1)],count=1,seed='a')
        with self.assertRaises(ValueError):select_sources([sample(1)],[],count=True,seed='a')


if __name__=='__main__':unittest.main()
