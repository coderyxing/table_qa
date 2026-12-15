import itertools
import unittest

from tableqa.order_witness import order_witness, streak_bounds


def grid(names, header="Player"):
    return dict(headers=[header, "Pick"], rows=[[v, str(3 + 10 * i)] for i, v in enumerate(names)])


def anchor(name, field="c0"):
    return dict(op="filter", column=field, type="text", cmp="eq", value=name)


END = {"op": "abstract"}


class OrderWitnessTest(unittest.TestCase):
    def test_neighbors_replay_actual_row_ids(self):
        t = grid(["Alpha", "Beta", "Gamma"])
        plan = [anchor("Beta"), dict(op="select", mode="first", n=1), END]
        q = "Who was the next player after Beta?"
        chosen = order_witness(q, t, plan)
        self.assertEqual(chosen["value"], "Gamma")
        self.assertEqual(chosen["operations"][0]["row_ids"], ["r2"])
        self.assertEqual(chosen["witness"]["anchors"], [1])
        self.assertTrue(chosen["teacher_bound"])
        self.assertEqual(order_witness("Which player was listed above Beta?", t)["value"], "Alpha")
        for change in ([anchor("Gamma"), END], [anchor("Beta", "c1"), END],
                       [anchor("Beta"), anchor("Gamma"), END],
                       [dict(op="select", mode="first", n=2), *plan]):
            self.assertIsNone(order_witness(q, t, change))

    def test_anchor_block_must_be_unambiguous(self):
        q = "What player is listed below Al?"
        self.assertEqual(order_witness(q, grid(["Al", "Al", "Albert"]))["value"], "Albert")
        for rows in (["Al", "B", "Al", "C"], ["B", "Al"], ["Al", ""], ["Albert", "Chris"]):
            self.assertIsNone(order_witness(q, grid(rows)))
        self.assertIsNone(order_witness("Which player was after Al?", grid(["Al", "B"])))
        self.assertIsNone(order_witness("Which player is above Al?", grid(["Al", "B"])))

    def test_count_open_interval_not_number_difference(self):
        t = grid(["Jo", "AJ", "PJ", "Mo"])
        q = "How many picks were between Mo and Jo?"
        v = order_witness(q, t, [anchor("Jo"), anchor("Mo"), END])
        self.assertEqual(v["value"], "2")
        self.assertEqual(v["witness"]["selected"], [1, 2])
        self.assertEqual(order_witness(q, grid(["Jo", "Mo"]))["value"], "0")
        self.assertIsNone(order_witness(q, grid(["Jo", "Mo", "Jo"])))
        self.assertIsNone(order_witness("How many years between Jo and Mo?", t))
        t["rows"].reverse()
        self.assertIsNone(order_witness(q, t))

    def test_order_must_match_the_event_cue(self):
        q = "Who was the player that the team picked after Pat?"
        t = grid(["Pat", "Jordan", "Sam"])
        self.assertEqual(order_witness(q, t)["value"], "Jordan")
        t["rows"][1][1] = t["rows"][0][1]
        self.assertIsNone(order_witness(q, t))

    def test_streak_bounds_exhaustive_through_six_rows(self):
        def longest(sequence):
            return max(map(len, "".join("1" if x else "0" for x in sequence).split("0")))
        for n in range(7):
            for mask in itertools.product([True, None, False], repeat=n):
                options = [[x] if x is not None else [False, True] for x in mask]
                possible = [longest(bits) for bits in itertools.product(*options)]
                self.assertEqual(streak_bounds(mask), (min(possible), max(possible)))
        with self.assertRaises(ValueError):
            streak_bounds([1, 0])

    def test_streak_refuses_unknown_outcomes_that_can_change_the_count(self):
        q = "How many consecutive wins did Green have?"
        t = dict(headers=["Winner", "Year"],
                 rows=[[name, str(2000 + i)] for i, name in enumerate(
                     ["Green", "Green", "Cyan", "", "Red", "Green"])])
        chosen = order_witness(q, t, [anchor("Green"), END])
        self.assertEqual(chosen["value"], "2")
        self.assertEqual(chosen["witness"]["unknown"], [3])
        t["rows"][2][0] = "Green"
        self.assertIsNone(order_witness(q, t))
        t["rows"][3][0] = "Red"
        self.assertEqual(order_witness(q, t)["value"], "3")

    def test_count_in_original_order_before_filtering(self):
        t = dict(headers=["Year", "Result"], rows=[["2021", "W"], ["2021", "L"],
                 ["2022", "W"], ["2023", "W"], ["2023", "W"]])
        q = "What was her maximum number of consecutive wins?"
        h = order_witness(q, t, [anchor("W", "c1"), END])
        self.assertEqual(h["value"], "3")
        self.assertEqual(h["witness"]["blocks"], [[0], [2, 3, 4]])
        t["rows"][2][0] = "2001"
        self.assertIsNone(order_witness(q, t))
