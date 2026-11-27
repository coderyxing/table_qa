"""文本否定的真实执行、来源和空表参数校验。"""
import unittest
from tableqa.core import TableState, execute, ExecutionError
from tableqa.operation_language import decode_operations, FOUR_TYPES


class TextNegationTests(unittest.TestCase):
    def test_complement_casefold_literal_and_immutable_input(self):
        state = TableState.from_table({'headers': ['Text'], 'rows':
            [['Alpha [x]'], ['ALPHA'], ['Beta'], [None], [''], [0]]})
        base = {'op': 'filter', 'column': 'c0', 'value': 'alpha', 'type': 'text'}
        positive = execute(state, dict(base, cmp='contains'))
        negative = execute(state, dict(base, cmp='not_contains'))
        self.assertEqual(negative.row_ids, ['r2', 'r3', 'r4', 'r5'])
        self.assertEqual(set(positive.row_ids) | set(negative.row_ids), set(state.row_ids))
        self.assertFalse(set(positive.row_ids) & set(negative.row_ids))
        self.assertEqual(len(state.rows), 6)
        self.assertEqual(negative.lineage['r2']['c0'], {'r2:c0'})
        literal = execute(state, dict(base, cmp='not_contains', value='[x]'))
        self.assertNotIn('r0', literal.row_ids)

    def test_four_types_decode_and_empty_table_validation(self):
        op = decode_operations([{'op': 'Select_key_rows', 'mode': 'filter',
            'column': 'c0', 'cmp': 'not_contains', 'value': 'a', 'type': 'text'}], FOUR_TYPES)[0]
        state = TableState.from_table({'headers': ['Text'], 'rows': []})
        self.assertEqual(execute(state, op).rows, [])
        with self.assertRaisesRegex(ExecutionError, 'Unknown comparator'):
            execute(state, dict(op, cmp='invented'))
        with self.assertRaisesRegex(ExecutionError, 'requires text'):
            execute(state, dict(op, type='number'))
