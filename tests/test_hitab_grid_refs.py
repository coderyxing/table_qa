import unittest
from tableqa.hitab_grid_refs import LEGEND, VERSION, transform


def example():
    return dict(history=[], evidence=[], structure_encoding=dict(version=VERSION, legend=LEGEND),
                state=dict(columns=["c0","c1","c2"], row_ids=["r0"],
                           rows=[["标题", [[["r0:c0","标题"]]], "top_header_row"]],
                           original_headers={"c0":["c0",[[["r0:c0","标题"]]]]}),
                hierarchical_structure=dict(raw_shape=[1,1], merged_regions=[
                    dict(range=[0,0,0,2], anchor_cell="r0:c0", anchor_value="标题",
                         visible_intersection=[0,0,0,0])]))


class GridTest(unittest.TestCase):
    def test_clipped_region(self):
        original = example()
        encoded = transform(original)
        self.assertEqual(encoded["state"]["rows"][0][1], [["r0:c0"]])
        self.assertEqual(transform(encoded, decode=True), example())
        self.assertEqual(original, example())

    def test_value_mismatch(self):
        source = example()
        source["state"]["rows"][0][0] = "other"
        with self.assertRaises(ValueError):
            transform(source)

    def test_projected_state(self):
        source = example()
        source["history"].append("filter")
        with self.assertRaises(ValueError):
            transform(source)

    def test_reference_outside_grid(self):
        source = transform(example())
        source["state"]["rows"][0][1] = [["r0:c1"]]
        with self.assertRaises(ValueError):
            transform(source, decode=True)

class AxisRunsTest(unittest.TestCase):
    def test_runs_preserve_coordinates_and_reject_gaps(self):
        import json
        from tableqa.hitab_grid_refs import encode_runs, unpack_runs
        source = example()
        source["hierarchical_structure"] = dict(raw_shape=[3, 1], merged_regions=[])
        state = source["state"]
        state["row_format"] = "value arrays aligned to columns; row_ids aligned to rows"
        state["row_ids"] = ["r0", "r1", "r2"]
        state["rows"].extend([["a", [[["r1:c0", "a"]]], "left_axis_row"],
                              ["b", [[["r2:c0", "b"]]], "left_axis_row"]])
        encoded = json.loads(encode_runs([{}, {"content":json.dumps(source)}])[1]["content"])
        runs = encoded["state"]["axis_runs"]
        self.assertEqual(runs[1], [1, 2, "left_axis_row", [["self"]]])
        self.assertEqual(unpack_runs(encoded), source)
        runs[1][0] = 2
        with self.assertRaises(ValueError):
            unpack_runs(encoded)
        runs.pop()
        with self.assertRaises(ValueError):
            unpack_runs(encoded)

class BudgetRoutingTest(unittest.TestCase):
    def test_exact_boundary_no_reencoding(self):
        from tableqa.hitab_budget_planner import choose
        original = object()
        message, decision = choose(original, lambda m: 3584, 3584)
        self.assertIs(message, original)
        self.assertEqual(decision["route"], "original")

    def test_compressed_limit_and_preserved_failure(self):
        from tableqa.hitab_budget_planner import choose
        from unittest.mock import patch
        original, compact = object(), object()
        with patch("tableqa.hitab_budget_planner.encode_runs", return_value=compact):
            for size, expected in [(3584, compact), (3585, original)]:
                message, decision = choose(original, lambda m: size if m is compact else 4500, 3584)
                self.assertIs(message, expected)
                self.assertEqual(decision["packed"], size)

    def test_invalid_grid_keeps_original(self):
        from tableqa.hitab_budget_planner import choose
        original = [{}, {"content":"{}"}]
        message, decision = choose(original, lambda m: 4000, 3584)
        self.assertIs(message, original)
        self.assertEqual(decision["route"], "unsupported")
