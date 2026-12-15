import unittest
from copy import deepcopy

from scripts.freeze_hitab_axis_support import clean, proposals
from tableqa.hitab_axis_support import terms, support, expanded_rows
from tableqa.hitab import encode_table, restore_table
from tests.test_hitab_left_nodes import sample


def node(cell, value):
    return dict(cell=cell, value=value)


class AxisSupport(unittest.TestCase):
    def test_lexical_boundaries_and_absent_signals(self):
        self.assertEqual(terms("2018, HOW MANY? Women; 20180"), {"women", "2018"})
        self.assertFalse(terms(None) | terms(False))
        paths = [[node("r1:c0", "males")], [node("r2:c0", "females")]]
        self.assertEqual(support(paths, terms("males"), "left")["ids"], ["r1"])
        self.assertIsNone(support(paths, terms("males and females"), "left"))
        self.assertIsNone(support(paths[:1], terms("males"), "left"))

    def test_reject_cross_path_conjunction_even_on_one_row(self):
        x = [node("r1:c0", "east"), node("r2:c1", "seniors")]
        y = [node("r3:c0", "west"), node("r2:c2", "juniors")]
        self.assertIsNone(support([x, y, [node("r4:c0", "north")]],
                                  terms("east juniors"), "left"))

    def test_top_axis_ties_keep_source_columns_in_numeric_order(self):
        paths = [[node("r0:c10", "2018")], [node("r0:c2", "2018")], [node("r0:c5", "2017")]]
        hit = support(paths, terms("in 2018"), "top")
        self.assertEqual(hit["ids"], ["c2", "c10"])
        self.assertEqual(set(hit["witnesses"]["2018"]), {"r0:c10", "r0:c2"})

    def test_shared_ancestor_and_different_descendants(self):
        root = node("r1:c0", "British Columbia")
        paths = [[root, node("r4:c1", "health staff")], [root, node("r5:c1", "city staff")],
                 [node("r6:c0", "Ontario"), node("r8:c1", "health staff")]]
        self.assertEqual(support(paths, terms("health staff in Columbia"), "left")["ids"], ["r4"])
        self.assertEqual(support(paths, terms("health"), "left")["ids"], ["r4", "r8"])
        self.assertIsNone(support(paths, terms("staff"), "left"))

    def test_empty_only_and_no_label_or_source_mutation(self):
        s = dict(sample(), id="test", question="How many femaleS seniors?", task="short")
        raw = restore_table(s["table"], s["_hitab"])
        for r in (2, 5):
            raw["texts"][r][0] = "seniors"
        s["table"], s["_hitab"] = encode_table(raw)
        ops = [dict(op="filter", column="c0", type="text", cmp="eq", value=v)
               for v in ("females", "seniors")]
        p = dict(id=s["id"], dataset="hitab", status="prepared",
                 operations=ops + [dict(op="abstract")])
        before = deepcopy([s, p])
        rows, evidence = expanded_rows(s, p)
        self.assertIs(rows[0]["fields"][1]["value"], False)
        self.assertEqual(evidence["added_rows"], ["r5"])
        prompts, _ = proposals(clean(s), p)
        self.assertNotIn("PRIVATE", str((evidence, prompts)))
        self.assertEqual([s, p], before)
        self.assertIsNone(expanded_rows(s, dict(p, status="failed")))
        self.assertIsNone(expanded_rows(s, dict(p, operations=p["operations"][1:])))
        self.assertIsNone(expanded_rows(s, dict(p, operations=[dict(op="sort")] + p["operations"])))
        with self.assertRaises(ValueError):
            expanded_rows(s, dict(p, id="other"))
        with self.assertRaises(ValueError):
            expanded_rows(s, dict(p, dataset="other"))
