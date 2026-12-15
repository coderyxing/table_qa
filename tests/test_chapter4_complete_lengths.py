"""完整表预算边界与失败未知口径；不使用短视图代替原表。"""
import json
import unittest

from scripts.audit_chapter4_complete_lengths import measure
from tableqa.longtable import complete_input_tokens


class Tokenizer:
    def __init__(self,n):self.n=n;self.messages=None
    def apply_chat_template(self,messages,**kwargs):
        self.messages=messages
        if self.n is None:raise MemoryError('synthetic resource failure')
        return [42]*self.n


class CompleteLengthTests(unittest.TestCase):
    def sample(self):
        return {'question':'Synthetic question','reference':'PRIVATE_REFERENCE',
            'table':{'headers':['x'],'types':['number'],'rows':[[i] for i in range(40)]}}

    def test_whole_table_private_isolation_and_exact_budget_boundary(self):
        for n,group in ((3584,'short'),(3585,'long')):
            tokenizer=Tokenizer(n);result=measure(self.sample(),tokenizer,complete_input_tokens)
            self.assertEqual(result['complete_input_tokens'],n)
            self.assertEqual(result['length_group'],group)
            self.assertEqual(json.loads(tokenizer.messages[1]['content'])['table']['rows'],[[i] for i in range(40)])
            self.assertNotIn('PRIVATE_REFERENCE',json.dumps(tokenizer.messages))

    def test_resource_failure_remains_unknown_instead_of_becoming_long(self):
        result=measure(self.sample(),Tokenizer(None),complete_input_tokens)
        self.assertIsNone(result['complete_input_tokens'])
        self.assertEqual(result['length_group'],'unknown')
        self.assertEqual(result['error'],'MemoryError')

    def test_incorrect_entry_cannot_silently_supply_a_view_length(self):
        with self.assertRaises(ValueError):measure(self.sample(),Tokenizer(10),lambda sample,tokenizer:10)
