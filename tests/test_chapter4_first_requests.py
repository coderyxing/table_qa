"""真实入口的首次消息及超限边界，合成tokenizer不冒充真实模型预算。"""
import json
import unittest

from scripts.preflight_chapter4_first_requests import first_request,VARIANTS


class FixtureTokenizer:
    def __init__(self,length=20):self.length=length
    def encode(self,text,**kwargs):return [1]*min(len(text),100)
    def apply_chat_template(self,messages,**kwargs):return [1]*self.length


class Chapter4FirstRequestsTests(unittest.TestCase):
    def sample(self):
        return {'dataset':'databench','id':'synthetic','table_id':'t','split':'train','task':'short',
                'question':'How many rows?','reference':'SECRET_REFERENCE',
                'table':{'headers':['x'],'types':['number'],'rows':[[1],[2]]}}

    def test_actual_group_entry_phases_and_private_reference_isolation(self):
        for name,protocol in VARIANTS.items():
            with self.subTest(name=name):
                entry=first_request(self.sample(),FixtureTokenizer(),FixtureTokenizer(21),protocol)
                self.assertEqual(entry['phase'],'answer' if name=='L0' else 'plan' if name in ('L1','L2') else 'view')
                self.assertEqual(entry['synthetic_backend_interruptions'],1)
                self.assertEqual(entry['teacher_input_tokens'],21)
                self.assertNotIn('SECRET_REFERENCE',json.dumps(entry['messages']))
                self.assertFalse(entry['sql_executed'])

    def test_over_budget_input_is_captured_without_backend_or_sql_execution(self):
        entry=first_request(self.sample(),FixtureTokenizer(3585),FixtureTokenizer(3590),VARIANTS['L4'])
        self.assertTrue(entry['student_input_over3584'])
        self.assertTrue(entry['teacher_input_over3584'])
        self.assertEqual(entry['synthetic_backend_interruptions'],0)
