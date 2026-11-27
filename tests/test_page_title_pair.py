"""标题对照必须只有公开title不同，不允许顺便修改证据或任务提示。"""
import json
import unittest
from copy import deepcopy
from scripts.prepare_page_title_pair import verify_title_only_messages


class PageTitlePairTests(unittest.TestCase):
    def pair(self):
        a=[{'role':'system','content':'same instructions'},
           {'role':'user','content':json.dumps({'title':'','question':'Q','evidence':[1,2]})}]
        b=deepcopy(a);b[1]['content']=json.dumps({'title':'Official title','question':'Q','evidence':[1,2]})
        return a,b

    def test_title_only_is_accepted(self):
        a,b=self.pair();verify_title_only_messages(a,b,'Official title')

    def test_actual_qa_field_is_table_title(self):
        a,b=self.pair()
        for msg in (a,b):
            value=json.loads(msg[1]['content']);value['table_title']=value.pop('title')
            msg[1]['content']=json.dumps(value)
        verify_title_only_messages(a,b,'Official title','table_title')
        with self.assertRaises(ValueError):verify_title_only_messages(a,b,'Official title')

    def test_changed_system_evidence_or_reference_is_rejected(self):
        for change in ('system','evidence','reference'):
            a,b=self.pair()
            if change=='system':b[0]['content']='different instructions'
            else:
                value=json.loads(b[1]['content']);value[change]=['changed'];b[1]['content']=json.dumps(value)
            with self.subTest(change=change),self.assertRaises(ValueError):
                verify_title_only_messages(a,b,'Official title')
