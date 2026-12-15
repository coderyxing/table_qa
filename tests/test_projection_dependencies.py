import unittest
from unittest.mock import patch

from tableqa.projection_dependencies import expand


class ProjectionDependencies(unittest.TestCase):
    def test_header_uses_whole_word(self):
        sample = dict(question="Game attendance?", table=dict(headers=["id", "Game", "games", "Attendance"]))
        self.assertEqual(expand(sample, ["c0"])[0], ["c0", "c1", "c3"])

    def test_transitive_sources(self):
        sample = dict(question="", table=dict(headers=["", "", "", "", "synthetic"]), _hitab=dict(raw_width=4))
        with patch("tableqa.hitab.public_structure", return_value={"merged_regions":[
                {"range":[0,0,0,1]}, {"range":[1,1,1,3]}]}):
            self.assertEqual(expand(sample, ["c3"])[0], ["c0","c1","c3"])
        with self.assertRaises(ValueError):
            expand(sample, ["c4"])

    def test_bad_columns(self):
        for columns in ([], ["c0","c0"], ["x0"], ["c1"]):
            with self.assertRaises(ValueError):
                expand(dict(question="", table=dict(headers=["a"])), columns)
