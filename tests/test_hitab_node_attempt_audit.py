"""接口诊断必须读真实字段，缺少完整独立重放凭证时禁止生成结论。"""
import json
from pathlib import Path
import tempfile
import unittest
from scripts.audit_hitab_node_attempts import projection_contract, audit


class NodeAttemptAuditTests(unittest.TestCase):
    def test_projection_fields_come_from_response_not_an_error_guess(self):
        def response(op):
            return {'text': json.dumps({'operations': [op]})}
        self.assertEqual(projection_contract(response({'op': 'Delete_unrelated_column', 'columns': ['c0']})),
                         {'keep_columns_present': False, 'columns_present': True})
        self.assertEqual(projection_contract(response({'op': 'Delete_unrelated_column', 'keep_columns': ['c0']})),
                         {'keep_columns_present': True, 'columns_present': False})
        for value in (None, {'text': 'broken'}, {'text': '[]'}, {'text': '{"operations":[null]}'},
                      response({'op': 'Select_key_rows', 'columns': ['c0']})):
            self.assertIsNone(projection_contract(value))

    def test_incomplete_replay_cannot_write_diagnostic(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / 'local-independent-replay.json').write_text(json.dumps({'plan_records_replayed': 100}))
            with self.assertRaisesRegex(ValueError, 'Full independent replay'):
                audit(base)
            self.assertFalse((base / 'node-interface-diagnostic.json').exists())
