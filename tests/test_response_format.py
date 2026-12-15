"""只验证确定的语法修复，保证不会补答案、选候选或放宽任务格式。"""
import unittest

from tableqa.core import ExecutionError
from tableqa.response_format import decode_response
from tableqa.row_abstracts import validate_answer


class ResponseFormatTests(unittest.TestCase):
    def test_valid_answer_and_plan_contents_are_unchanged(self):
        for text in ['{"answer":["New York",100.0]}', '{"answer":0}',
                     '{"answer":"A: 3; B: 4."}', '{"operations":[]}',
                     '{"answer":["1,2","100","100.0"]}']:
            value = decode_response(text)
            self.assertEqual(value['audit']['actions'],[])
            import json
            self.assertEqual(value['value'],json.loads(text))

    def test_singleton_envelope_and_complete_fence(self):
        result = decode_response('```json\n[{"answer":["A"]}]\n```')
        self.assertEqual(validate_answer(result['value'],'short'),['A'])
        self.assertEqual(result['audit']['actions'],
                         ['remove_complete_json_fence','unwrap_singleton_object_array'])

    def test_unique_closers_preserve_quoted_brackets_and_escape(self):
        result = decode_response('[{"answer":["A } ]", "B\\\"C"]')
        self.assertEqual(result['audit']['appended_suffix'],'}]')
        self.assertEqual(result['value'],{'answer':['A } ]','B"C']})

    def test_refuses_truncation_ambiguity_duplicate_keys_and_extra_prose(self):
        for text in ['{"answer":"unterminated', '{"answer":', '{"answer":[1,',
                     '[{"answer":0},{"answer":1}]','{"answer":0,"answer":1}',
                     'Answer: {"answer":1}', '{"answer":1} extra',
                     '{"answer":[1}', '```json\n{"answer":1}',
                     '{"answer":NaN}', '{"answer":1e999}', '[]', '"A"']:
            with self.subTest(text=text), self.assertRaises(ValueError):
                decode_response(text)

    def test_does_not_coerce_wrong_task_types_or_modify_inner_array(self):
        for text, task in [('[{"answer":true}]','verification'),
                           ('[{"answer":100}]','short'),
                           ('[{"answer":["A"]}]','freeform'),
                           ('{"answer":[{"answer":"A"}]}','short')]:
            parsed = decode_response(text)
            with self.subTest(text=text), self.assertRaises(ExecutionError):
                validate_answer(parsed['value'],task)

    def test_resource_bounds_and_missing_suffix_do_not_enable_deep_payloads(self):
        with self.assertRaises(ValueError):decode_response(' '*65537)
        with self.assertRaises(ValueError):decode_response('['*65)
        with self.assertRaises(ValueError):decode_response('['*65+'{}'+']'*65)
        with self.assertRaises(ValueError):decode_response('['*9+'{}')

    def test_known_generation_truncation_is_not_repaired_into_a_partial_number(self):
        with self.assertRaises(ExecutionError):
            decode_response('{"answer":[100',output_limit_hit=True)
        self.assertEqual(decode_response('[{"answer":[100]}]',output_limit_hit=True)['value'],
                         {'answer':[100]})


if __name__ == '__main__':
    unittest.main()
