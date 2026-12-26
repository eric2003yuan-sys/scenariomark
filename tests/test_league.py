"""Acceptance checks on the attributed public example, with all denominators explicit."""

import unittest
from pathlib import Path

from scenariomark import compare_csv

FILES = tuple(
    Path(__file__).resolve().parents[1] / "examples" / "league" / name
    for name in ("A.csv", "B.csv", "outcomes.csv")
)


class LeagueTests(unittest.TestCase):
    def test_strict_pairing(self):
        summary = compare_csv(*FILES, low=-1, high=1)["summary"]
        self.assertEqual(summary["events"], 380)
        self.assertEqual(summary["paired"], 227)
        self.assertEqual(
            summary["exclusions"], {"a.probability_sum": 101, "b.probability_sum": 74}
        )

    def test_rescaled_pairs(self):
        summary = compare_csv(*FILES, low=-1, high=1, allow_rounding=True)["summary"]
        self.assertEqual(summary["paired"], 380)
        self.assertEqual(summary["flags"]["top_changed"], 57)
        self.assertEqual(summary["flags"]["date_mismatch"], 135)
        self.assertAlmostEqual(summary["rps"]["a"], 0.21126058430500935)
        self.assertAlmostEqual(summary["rps"]["b"], 0.20027969141419907)

    def test_date_match(self):
        summary = compare_csv(*FILES, low=-1, high=1, allow_rounding=True, match_date=True)[
            "summary"
        ]
        self.assertEqual(summary["paired"], 245)
        self.assertEqual(summary["exclusions"], {"date_mismatch": 135})
        self.assertAlmostEqual(summary["rps"]["delta"], -0.009559873423932703)
