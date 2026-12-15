import json
import tempfile
import unittest
from pathlib import Path

from scripts.inventory_unseen_tables import historical_keys, select


def sample(uid, tid, value):
    return dict(id=uid, table_id=tid, dataset="hitab", split="validation",
                table=dict(headers=["a"], rows=[[value]]))


class InventoryTest(unittest.TestCase):
    def test_raw_pool_is_not_a_prediction(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            raw = root / "raw/data"
            raw.mkdir(parents=True)
            (raw / "dev_samples.jsonl").write_text(json.dumps(sample("a", "A", 1)))
            (root / "predictions.jsonl").write_text('{"dataset":"hitab","id":"b"}')
            prior, files = historical_keys(root)
            self.assertEqual(len(files), 1)
            pool = [sample("a", "A", 1), sample("c", "B", 2),
                    sample("d", "D", 2), sample("b", "B", 2)]
            self.assertEqual(select(pool, "hitab", set(), prior)["selected"],
                             [dict(id="a", table_id="A")])

    def test_order_labels_and_cap(self):
        pool = [sample(str(i), str(i), i) for i in range(105)]
        first = select(pool, "hitab", set(), set())
        self.assertEqual(len(first["selected"]), 100)
        for row in pool:
            row["answer"] = 1
        self.assertEqual(first, select(reversed(pool), "hitab", set(), set()))

    def test_reject_test(self):
        with self.assertRaises(ValueError):
            select([dict(sample("a", "A", 1), split="test")], "hitab", set(), set())
