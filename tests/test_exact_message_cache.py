"""拒绝跨来源、模型、提示和token复用；冲突答案不能按金标选取。"""
import unittest
from tableqa.exact_message_cache import fingerprint,lookup


class ExactMessageCacheTests(unittest.TestCase):
    def setUp(self):
        self.source='source-hash';self.model={'weights':'sha','seed':42}
        self.messages=[{'role':'user','content':'Exact evidence'}];self.ids=[1,2]
        self.key=fingerprint(self.source,self.model,self.messages,self.ids)

    def test_identical_cache_hit_preserves_zero_answer(self):
        result=lookup([{'key':self.key,'answer':0,'origin':'a'}],self.source,self.model,self.messages,self.ids)
        self.assertEqual(result['status'],'matched');self.assertEqual(result['answer'],0)

    def test_any_identity_change_is_a_miss(self):
        rows=[{'key':self.key,'answer':1,'origin':'a'}]
        for args in [('other',self.model,self.messages,self.ids),(self.source,{'weights':'other'},self.messages,self.ids),
                     (self.source,self.model,[{'role':'user','content':'Different'}],self.ids),
                     (self.source,self.model,self.messages,[1,3])]:
            self.assertEqual(lookup(rows,*args)['status'],'missing')

    def test_conflict_is_unknown_not_answer_selection(self):
        rows=[{'key':self.key,'answer':v,'origin':str(v)} for v in [0,1]]
        result=lookup(rows,self.source,self.model,self.messages,self.ids)
        self.assertEqual(result['status'],'conflicting');self.assertNotIn('answer',result)

    def test_missing_token_or_model_identity_cannot_be_reused(self):
        with self.assertRaises(ValueError):fingerprint(self.source,{},self.messages,self.ids)
        with self.assertRaises(ValueError):fingerprint(self.source,self.model,self.messages,[])
