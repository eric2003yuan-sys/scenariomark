import itertools
import math
import unittest

from scenariomark import Scenario, score


class ScoringTests(unittest.TestCase):
    cases = [
        Scenario("optimistic", 0.60, -2),
        Scenario("expected", 0.30, 0),
        Scenario("risk", 0.10, 6),
    ]

    def test_asymmetric_thresholds(self):
        # A delivery three hours early crosses -2, even though it has not crossed -6.
        result = score(self.cases, -3)
        self.assertEqual((result.winner, result.role), ("optimistic", "low"))
        self.assertAlmostEqual(result.brier, 0.26 / 3)
        self.assertAlmostEqual(result.rps, 0.085)

    def test_permutation_invariant(self):
        for actual in (-3, 0, 9):
            for perm in itertools.permutations(self.cases):
                self.assertEqual(score(perm, actual), score(self.cases, actual))

    def test_signed_targets_on_one_side(self):
        cases = [Scenario("A", 0.1, 8), Scenario("B", 0.6, 1), Scenario("C", 0.3, 2)]
        self.assertEqual(score(cases, 0).winner, "B")
        self.assertEqual(score(cases, 4).winner, "C")
        self.assertEqual(score(cases, 9).winner, "A")

    def test_outer_thresholds_are_inclusive(self):
        for actual, role in [(-2, "low"), (-1.999, "middle"), (5.99, "middle"), (6, "high")]:
            self.assertEqual(score(self.cases, actual).role, role)

    def test_perfect_prediction(self):
        items = [Scenario(str(i), float(i == 0), i) for i in range(3)]
        self.assertEqual(score(items, 0).rps, 0)
        self.assertEqual(score(items, 0).brier, 0)

    def test_distance_penalty(self):
        items = [Scenario(str(i), float(i == 0), i) for i in range(3)]
        near, far = score(items, 1), score(items, 2)
        self.assertEqual(near.brier, far.brier)
        self.assertEqual(near.rps, 0.5)
        self.assertEqual(far.rps, 1)

    def test_reference_cumulative_scores(self):
        # An exhaustive grid of integer percentages in steps of 5%.
        for a in range(21):
            for b in range(21 - a):
                probs = [a / 20, b / 20, (20 - a - b) / 20]
                cases = [Scenario(str(i), p, i) for i, p in enumerate(probs)]
                for j in range(3):
                    r = score(cases, j)
                    rps = sum((sum(probs[: i + 1]) - int(j <= i)) ** 2 for i in range(2)) / 2
                    self.assertAlmostEqual(r.rps, rps)
                    self.assertAlmostEqual(
                        r.brier, (1 + sum(p * p for p in probs) - 2 * probs[j]) / 3
                    )

    def test_invalid_numbers(self):
        for bad in (None, True, "2", math.nan, math.inf, -math.inf, 10**1000):
            with self.assertRaises(ValueError):
                Scenario("A", bad, 1)
            with self.assertRaises(ValueError):
                Scenario("A", 1, bad)
            with self.assertRaises(ValueError):
                score(self.cases, bad)

    def test_invalid_labels(self):
        for label in (None, "", " ", "leading ", "\t", "a" * 121):
            with self.assertRaises(ValueError):
                Scenario(label, 1, 1)

    def test_strict_validation(self):
        for p in (-1, 1.1):
            with self.assertRaisesRegex(ValueError, "between"):
                Scenario("A", p, 1)
        for items, reason in [
            ([], "three"),
            ([1, 2, 3], "three"),
            ([*self.cases[:2], Scenario("expected", 0.1, 4)], "labels"),
            ([*self.cases[:2], Scenario("C", 0.1, 0)], "targets"),
            ([*self.cases[:2], Scenario("C", 0.09, 4)], "sum"),
        ]:
            with self.assertRaisesRegex(ValueError, reason):
                score(items, 0)
