"""完整阶段受控请求不是教师准确率，也不能取消消融组的在线修复机会。"""
import unittest

from scripts.audit_chapter4_full_stages import run_case,scenarios


class Tokenizer:
    def encode(self,text,**kwargs):return list(range(min(len(text),100)))
    def apply_chat_template(self,messages,**kwargs):return [1,2,3]


class Chapter4FullStagesTests(unittest.TestCase):
    def sample(self,value=1):
        return {'dataset':'databench','id':'synthetic','split':'train','task':'short','table_id':'t',
                'question':'A synthetic fixture only','reference':'PRIVATE',
                'table':{'headers':['x'],'types':['number'],'rows':[[value],[2]]}}

    def test_all_twelve_flows_execute_and_replay_with_bounded_calls(self):
        for name,(protocol,replies) in scenarios(1).items():
            result=run_case(self.sample(),Tokenizer(),Tokenizer(),protocol,replies)
            with self.subTest(name=name):
                self.assertTrue(result['fixture_output_matches'],result['unhandled_exception'])
                self.assertTrue(result['replayed'])
                self.assertLessEqual(result['prediction']['metrics']['model_calls'],5 if protocol.group=='L4' else 3)
                self.assertFalse(result['question_semantics_checked'])
                self.assertFalse(result['training_approved'])

    def test_no_repair_training_keeps_online_repair_and_generic_feedback_changes(self):
        choices=scenarios(1)
        full=run_case(self.sample(),Tokenizer(),Tokenizer(),*choices['L4_probe_repair'])
        masked=run_case(self.sample(),Tokenizer(),Tokenizer(),*choices['L4_no_repair_training_probe_repair'])
        self.assertEqual(full['history'],masked['history'])
        self.assertEqual(full['prediction']['metrics']['repairs'],1)
        generic=run_case(self.sample(),Tokenizer(),Tokenizer(),*choices['L4_generic_repair'])
        import json
        feedback=json.loads(generic['history'][2]['messages'][1]['content'])['feedback']
        self.assertEqual(feedback,{'code':'PLAN_FAILED'})
        disabled=run_case(self.sample(),Tokenizer(),Tokenizer(),*choices['L4_no_probe_forced_repair'])
        self.assertEqual(disabled['prediction']['metrics']['probes'],0)
        self.assertEqual(disabled['prediction']['metrics']['repairs'],1)

    def test_unhandled_executor_exception_is_preserved_and_never_scored(self):
        protocol,replies=scenarios(1)['L2']
        result=run_case(self.sample(2**80),Tokenizer(),Tokenizer(),protocol,replies)
        self.assertIsNone(result['prediction'])
        self.assertEqual(result['unhandled_exception']['type'],'OverflowError')
        self.assertFalse(result['fixture_output_matches'])
        self.assertFalse(result['training_approved'])
