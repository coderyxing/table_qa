import unittest

from tableqa.hitab_literal_paths import anchors, supplement
from tableqa.hitab import encode_table, restore_table
from tests.test_hitab_left_nodes import sample


class SupplementTests(unittest.TestCase):
    def setUp(self):
        s = sample()
        raw = restore_table(s["table"], s["_hitab"])
        for i in (2, 5):
            raw["texts"][i][0] = "Seniors"
        s["table"], s["_hitab"] = encode_table(raw)
        self.s = dict(s, id="unit", task="short", title="Age", question="Mean for femaleS seniors?")

    def view(self, ops, mode, limit=3584):
        p = dict(id="unit", status="prepared", operations=ops + [dict(op="abstract")])
        return supplement(self.s, p, lambda _: 100, mode=mode, limit=limit)

    def test_projected_row_is_only_a_column_supplement(self):
        ops = [dict(op="project", columns=["c0"])]
        self.assertIsNone(self.view(ops, "rows"))
        out = self.view(ops, "columns", 100)
        self.assertEqual(out["added"], ["r5"])
        self.assertNotIn("PRIVATE", str(out))
        self.assertEqual(out, self.view(ops, "both"))
        self.assertIsNone(self.view(ops, "both", 99))
        self.assertIsNone(self.view([], "both"))

    def test_empty_conjunction_retains_original_result(self):
        ops = [dict(op="filter", column="c0", type="text", cmp="eq", value=v)
               for v in ("females", "Seniors")]
        self.assertIsNone(self.view(ops, "columns"))
        out = self.view(ops, "rows")
        self.assertEqual(out["added"], ["r5"])
        self.assertEqual(out, self.view(ops, "both"))
        self.assertIn("empty_result", out["messages"][1]["content"].split("\nAdditional")[0])


class LiteralPathTests(unittest.TestCase):
    def setUp(self):
        self.parent = dict(cell="r1:c0", value="New York")
        self.child = dict(cell="r2:c1", value="2011")

    def test_unique_branch_and_descendants(self):
        path = [self.parent, self.child]
        paths = [path, path + [dict(cell="r3:c2", value="Total")]]
        self.assertEqual(anchors("In 2011, New York?", paths), ["r1:c0", "r2:c1"])
        self.assertIsNone(anchors("20110 new york", paths))

    def test_refuse_siblings_or_two_plausible_paths(self):
        self.assertIsNone(anchors("2011 New York", [[self.parent], [self.child]]))
        paths = [[self.parent, self.child], [self.parent, dict(self.child, cell="r4:c1")]]
        self.assertIsNone(anchors("2011 New York", paths))

    def test_nested_label_is_one_mention(self):
        paths = [[self.parent, dict(cell="r3:c0", value="York")]]
        self.assertIsNone(anchors("New York", paths))
