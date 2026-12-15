import unittest
from scripts.build_wikitq_internal_folds import keys, partition


def sample(i, values):
    return dict(dataset="wikitq", split="train", id=str(i), table_id=str(i),
                table=dict(headers=["field"], rows=[[v] for v in values]))


class FoldIsolation(unittest.TestCase):
    def test_reordered_alias_and_exclusion(self):
        a, b, c = sample(1, "ab"), sample(2, "ba"), sample(3, "c")
        folds = partition([a, b, c], set())
        self.assertEqual(sorted(len(g["ids"]) for f in folds for g in f), [1, 2])
        self.assertEqual(folds, partition([c, dict(b, reference="changed"), a], set()))
        self.assertEqual(partition([a, b, c], keys(a)), partition([c], set()))

    def test_reject_duplicate_and_wrong_split(self):
        a = sample(1, "a")
        for rows in ([a, a], [dict(a, split="validation")]):
            with self.assertRaises(ValueError):
                partition(rows, set())
