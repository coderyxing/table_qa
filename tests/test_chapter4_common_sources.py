"""共同队列先排除评测表及历史题，不能依据组别成功替换样本。"""
from copy import deepcopy
import unittest

from scripts.prepare_chapter4_common_sources import select_ids,source_identities


def row(uid,table,fp,split='train'):
    return {'dataset':'databench','split':split,'id':uid,'table_id':table,'table_fingerprint':fp}


class Chapter4CommonSourcesTests(unittest.TestCase):
    def test_evaluation_alias_and_used_question_excluded_before_hash_ranking(self):
        identities=[row('a','old_train','fa'),row('b','old_train','fa'),row('c','fresh','fc'),
                    row('leak','alias','fe'),row('dev','eval','fe','validation')]
        selected,report=select_ids(identities,{'a'},count=2,seed='fixed')
        self.assertEqual(set(selected),{'b','c'})
        self.assertEqual(select_ids(list(reversed(identities)),{'a'},count=2,seed='fixed')[0],selected)
        self.assertEqual(report['excluded_question_reasons']['evaluation_table_fingerprint'],1)
        with self.assertRaises(ValueError):select_ids(identities,{'a'},count=3)

    def test_conflicting_table_identity_or_extra_ranking_features_rejected(self):
        first=row('a','same','fp')
        for other in (row('b','same','different'),{**row('b','other','fb'),'reference':'easy'}):
            with self.subTest(other=other),self.assertRaises(ValueError):select_ids([first,other],set(),count=1)
        with self.assertRaises(ValueError):select_ids([first,deepcopy(first)],set(),count=1)

    def test_registry_does_not_copy_question_reference_or_model_messages(self):
        value={'samples':[dict(row('a','t','f'),question='secret question',reference='secret label')],
               'messages':[row('invented','t','f')]}
        result=list(source_identities(value))
        self.assertEqual(result,[row('a','t','f')])
