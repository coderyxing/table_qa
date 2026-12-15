import unittest

from tableqa.hitab_empty_path import match_groups


class PathTests(unittest.TestCase):
    def test_same_branch_only(self):
        a = dict(cell="r2:c0", value="Women")
        b = dict(cell="r3:c0", value="Low earnings")
        filters = [dict(column="c0", cmp="contains", value="women"),
                   dict(column="c0", cmp="eq", value="low earnings")]
        self.assertEqual(match_groups([[a], [b]], filters), [])
        self.assertEqual(match_groups([[a, b], [a, b]], filters), [["r2:c0", "r3:c0"]])
        self.assertEqual(match_groups([[a, b, dict(a, cell="r4:c0")]], filters), [])
        filters[0]["value"] = "men"
        self.assertEqual(match_groups([[a, b]], filters), [])
        filters[0].update(value="women", column="c1")
        self.assertEqual(match_groups([[a, b]], filters), [])
