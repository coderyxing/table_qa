import unittest

from scripts.audit_hitab_overlap import common_rows, contrast


class TestOverlap(unittest.TestCase):
    def test_join_by_batch_index_and_identity(self):
        a = dict(index=1, id="x", plan="p", remaining_repairs=1)
        b = dict(index=1, id="x", plan="p", remaining=1)
        self.assertEqual(list(common_rows([a], [b, dict(b, id="q", index=2)])), [(1, a, b)])
        for field in ({"id": "y"}, {"plan": "other"}, {"remaining": 0}):
            with self.assertRaisesRegex(ValueError, "Unequal"):
                list(common_rows([a], [{**b, **field}]))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(common_rows([a, a], [b]))

    def test_instruction_comparison_requires_same_user_message(self):
        samples = [dict(dataset="hitab", id=str(i), table_id=str(i),
                        table={"headers": ["h"], "rows": [[i]]}) for i in range(3)]
        cases = [dict(id=str(i), same_user=i != 1, tokens=dict(matched=110, paths=100, context=130))
                 for i in range(3)]
        scores = [dict(paths=0, matched=1, context=1),
                  dict(paths=1, matched=0, context=0),
                  dict(paths=1, matched=1, context=0)]
        system = contrast(samples, cases, scores, "paths", "matched")
        self.assertEqual(system["ids"], ["0", "2"])
        self.assertEqual(system["correct"], [1, 2])
        self.assertEqual(system["tokens"], [200, 220])
        self.assertEqual(system["paired"]["difference_b_minus_a"], 0.5)
        parent = contrast(samples, cases, scores, "matched", "context")
        self.assertEqual(parent["paired"]["n_questions"], 3)
        self.assertEqual(parent["correct"], [2, 1])
        with self.assertRaises(ValueError):
            contrast(samples, cases, scores, "context", "paths")
        with self.assertRaises(ValueError):
            contrast(samples, cases, scores[:-1], "paths", "matched")
