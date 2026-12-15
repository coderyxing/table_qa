import unittest

from tableqa.fetaqa_parallel_rows import parallel_rows


class ParallelRows(unittest.TestCase):
    def test_preserve_common_predicate_and_original_order(self):
        table = dict(headers=["team", "year"], rows=[["B", "1999"], ["A", "2000"], ["B", "2000"]])
        def eq(c, v):
            return dict(op="filter", column=c, type="text", cmp="eq", value=v)
        ops = [eq("c0", "A"), eq("c1", "2000"), eq("c0", "B"), dict(op="abstract")]
        result = parallel_rows(table, ops)
        self.assertEqual(result["rows"], ["r1", "r2"])
        self.assertEqual(result["branches"][1], dict(step=2, row_ids=["r2"]))
        self.assertIsNone(parallel_rows(table, ops[:2] + ops[-1:]))
        ops[2] = eq("c0", "C")
        self.assertIsNone(parallel_rows(table, ops))
