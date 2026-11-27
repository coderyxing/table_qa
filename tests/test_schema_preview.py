"""小视图不能缩小真实执行行域，空预览不能被伪装成空原表。"""
from copy import deepcopy
import json
import unittest

from tableqa.budget_rescue import initial_messages
from tableqa.schema_preview import preview_messages, prepare, choose
from tableqa.models import ReplayModel
from scripts.run_accuracy_study import cfg
from tests import test_hitab as fixtures


class SchemaPreviewTests(unittest.TestCase):
    def sample(self):
        return fixtures.HiTabAdapterTests().sample()

    def test_global_count_uses_full_table_even_when_model_sees_one_row(self):
        source = self.sample();total = len(source['table']['rows'])
        self.assertGreater(total, 1)
        plan = {'operations': [
            {'op': 'Groupby_or_sortby_column', 'mode': 'groupby', 'by': [],
             'aggregations': [{'fn': 'count', 'as': 'n'}]},
            {'op': 'Generate_key_rows_abstract'}]}
        result = prepare(source, ReplayModel([plan]), cfg(), 1)
        self.assertEqual(result['status'], 'prepared')
        view = json.loads(result['generation_trace'][0]['messages'][1]['content'])
        self.assertEqual(len(view['state']['rows']), 1)
        self.assertEqual(view['view_scope']['full_executor_row_count'], total)
        self.assertEqual(result['trace'][0]['after']['rows'][0]['n'], total)
        self.assertEqual(len(result['trace'][0]['before']['rows']), total)

    def test_zero_preview_preserves_columns_and_says_rows_are_omitted(self):
        source = self.sample();old = initial_messages(source, cfg());before = deepcopy(old)
        short = preview_messages(old, source['_hitab']['raw_width'], 0)
        payload = json.loads(short[1]['content']);original = json.loads(old[1]['content'])
        self.assertEqual(payload['state']['rows'], [])
        self.assertEqual(payload['state']['row_ids'], [])
        self.assertEqual(payload['state']['columns'], original['state']['columns'])
        self.assertGreater(payload['view_scope']['omitted_row_count'], 0)
        self.assertEqual(old, before)

    def test_private_answers_cannot_change_preview(self):
        source = self.sample();changed = deepcopy(source)
        changed['reference'] = ['HIDDEN_REFERENCE_CHANGED']
        self.assertEqual(preview_messages(initial_messages(source, cfg()), source['_hitab']['raw_width'], 1),
                         preview_messages(initial_messages(changed, cfg()), changed['_hitab']['raw_width'], 1))

    def test_budgeted_input_is_not_changed(self):
        class Small:
            def apply_chat_template(self, messages, **kwargs):
                return [0]*100
        result = choose(self.sample(), cfg(), Small())
        self.assertEqual(result['action'], 'keep_original')
        self.assertIsNone(result['maximum_rows'])

    def test_invalid_view_limits_are_rejected(self):
        source = self.sample();messages = initial_messages(source, cfg())
        for limit in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                preview_messages(messages, source['_hitab']['raw_width'], limit)


if __name__ == '__main__':
    unittest.main()
