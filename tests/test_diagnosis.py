import contextlib
import io
import json
import math
import random
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from scenariomark import (
    Scenario,
    calibration_stability,
    diagnose,
    diagnosis_example,
    loss_bounds,
    range_effect,
    render_diagnosis,
    score,
)
from scenariomark.cli import main


def sample(key="one", month=1, value=0, probs=(0.2, 0.5, 0.3), **extras):
    return dict(
        id=key,
        issued_at=f"2024-{month:02d}-01T00:00:00Z",
        resolved_at=f"2024-{month:02d}-04T00:00:00Z",
        actual=value,
        scenarios=[
            dict(label=k, target=t, probability=p)
            for k, t, p in zip("abc", [-3, 0, 7], probs, strict=True)
        ],
        **extras,
    )


def change(**kwargs):
    return dict(
        dict(
            name="policy", cutoffs=[-3, 7], known_at="2023-12-31T09:00:00Z", before=[0.2, 0.3, 0.5]
        ),
        **kwargs,
    )


def trial(name="x", **spec):
    return dict(dict(name=name, kind="shift", amount=0.12, low=0.5, high=0.6), **spec)


def simulate(*rows, rule=None):
    return diagnose(rows, plan=dict(rules=[rule or trial()]))["rules"][0]


class DiagnosticTests(unittest.TestCase):
    def test_same_inputs_unchanged(self):
        records, plan = diagnosis_example()
        frozen = deepcopy((records, plan))
        result = diagnose(records, plan=plan)
        self.assertEqual((records, plan), frozen)
        reverse = diagnose(reversed(records), plan=plan)
        self.assertEqual(result, reverse)
        self.assertTrue(result["independent_counts_checked"])
        self.assertEqual(result["summary"]["scored"], 216)
        self.assertEqual(len(result["interval_checks"]), 3)
        self.assertIn("repeated_harm", {x["pattern"] for x in result["rules"]})

    def test_arbitrary_order(self):
        r = sample()
        r["scenarios"].reverse()
        x = simulate(r)
        self.assertEqual(x["pairs"][0]["before"], [0.2, 0.5, 0.3])
        self.assertAlmostEqual(x["pairs"][0]["after"][0], 0.152)

    def test_paired_loss_is_published_score_difference(self):
        for v in [-5, -3, 0, 7, 20]:
            p = simulate(sample(value=v))["pairs"][0]
            for field, side in (("before", "before"), ("after", "after")):
                s = score(
                    [
                        Scenario(k, v, t)
                        for k, v, t in zip("abc", p[field], [-3, 0, 7], strict=True)
                    ],
                    v,
                )
                self.assertAlmostEqual(s.brier, p["brier_" + side])
                self.assertAlmostEqual(s.rps, p["rps_" + side])
            self.assertAlmostEqual(p["brier_saved"], p["brier_before"] - p["brier_after"])

    def test_reversal_and_recovery(self):
        a, b, c = sample(), sample("two", 2, value=7), sample("three", 3, value=6)
        self.assertEqual(simulate(a, b)["pattern"], "reversal")
        self.assertEqual(simulate(a, b, c)["pattern"], "recovery")
        self.assertEqual(simulate(a, b)["recent_evidence"], "insufficient_data")

    def test_missing_window_breaks_comparison(self):
        a, b = sample(), sample("two", 3, 7)
        self.assertEqual(simulate(a, b)["pattern"], "no_adjacent_comparison")
        z = diagnose([a, b], as_of="2024-04-15T05:00:00Z", plan={"rules": [trial()]})
        self.assertEqual(z["rules"][0]["pattern"], "no_recent_pairs")
        self.assertIsNone(z["periods"][-1]["brier"])

    def test_declared_windows_count_all_statuses(self):
        A, B = sample(), sample("other", 2)
        B["scenarios"][0]["target"] = 0
        plan = {
            "periods": [
                dict(name="start", start=A["issued_at"]),
                dict(name="end", start=B["issued_at"]),
            ],
            "expected_counts": {"start": 1, "end": 1},
        }
        result = diagnose([A, B], plan=plan)
        self.assertEqual(result["summary"]["excluded"], 1)
        self.assertEqual(result["periods"][1]["n"], 0)
        for counts in ({"start": 1}, {"start": 2, "end": 0}, {"start": True, "end": 1}):
            with self.assertRaises(ValueError):
                diagnose([A, B], plan=dict(plan, expected_counts=counts))

    def test_coverage_and_mix(self):
        rows = [
            sample("a", tags={"mode": "A"}),
            sample("b", tags={"mode": "B"}),
            sample("c", 2, 7, tags={"mode": "A"}),
            sample("d", 2, 7, tags={"mode": "A"}),
            sample("e", 2, 0, tags={"mode": "C"}),
        ]
        out = diagnose(rows)
        x = next(t for t in out["dimensions"] if t["field"] == "mode")["change"]
        self.assertAlmostEqual(sum(x[k] for k in ("mix", "within", "entry_exit")), x["total"])
        self.assertAlmostEqual(x["total"], out["periods"][1]["brier"] - out["periods"][0]["brier"])
        self.assertNotEqual(x["entry_exit"], 0)
        self.assertAlmostEqual(sum(t["total"] for t in x["terms"]), x["total"])

    def test_same_month_same_cluster_does_not_make_revisions(self):
        rows = [sample(str(i), cluster="A") for i in range(5)] + [
            sample("y", value=7, cluster="B")
        ]
        x = diagnose(rows, plan=dict(rules=[trial()]))
        self.assertEqual(x["revision_pairs"], 0)
        self.assertEqual(x["summary"]["clusters"], 2)
        s = x["rules"][0]["summary"]
        self.assertEqual(s["events"], 2)
        self.assertNotAlmostEqual(s["event_brier_saved"], s["brier_saved"])

    def test_as_of_masks_labels_and_changes(self):
        after = sample(value=12345, change=change())
        r = diagnose([after, sample("invisible", 2)], as_of="2024-01-02T07:00:00Z")
        self.assertEqual(r["summary"]["pending"], 1)
        self.assertEqual(r["summary"]["scored"], 0)
        self.assertNotIn("12345", json.dumps(r))
        self.assertNotIn("invisible", json.dumps(r))
        self.assertIsNone(r["order_check"])
        self.assertEqual(r["rules"][0]["summary"]["n"], 0)
        self.assertEqual(diagnose([after], as_of="2020-01-01T00:00:00Z")["periods"], [])

    def test_available_and_outside(self):
        x = simulate(sample(), sample("b", 2), rule=trial(available_at="2024-01-02T00:00:00Z"))
        self.assertEqual(x["skipped"], {"rule_not_yet_available": 1})
        self.assertEqual(
            simulate(sample(), rule=trial(amount=0.6))["skipped"], {"outside_domain": 1}
        )
        self.assertEqual(simulate(sample(probs=(0.5, 0.5, 0)))["skipped"], {"ambiguous": 1})
        self.assertEqual(
            simulate(sample(probs=(0.5, 0.5, 0)), rule=trial(role="low"))["summary"]["n"], 1
        )
        self.assertEqual(simulate(sample(probs=(0.6, 0.3, 0.1)))["summary"]["n"], 0)

    def test_transfer_and_smoothing(self):
        a = simulate(
            sample(),
            rule={"name": "a", "kind": "transfer", "from": "low", "to": "middle", "amount": 0.45},
        )
        self.assertEqual(a["pairs"][0]["after"], [0, 0.7, 0.3])
        b = simulate(sample(), rule={"name": "b", "kind": "smooth", "amount": 1})
        self.assertEqual(b["pairs"][0]["after"], [1 / 3] * 3)

    def test_skips_late_change_and_cutoff_disagreement(self):
        items = [
            sample("a", change=change(known_at="2024-01-03T00:00:00Z")),
            sample("b", change=change(cutoffs=[-4, 7])),
            sample("c", change=change(before=[1, 1, 1])),
            sample("d", change=change()),
        ]
        res = diagnose(items)
        r = res["rules"][0]
        self.assertEqual(r["kind"], "recorded")
        self.assertEqual(sum(r["skipped"].values()), 3)
        self.assertEqual(r["summary"]["n"], 1)
        self.assertEqual(r["pairs"][0]["after"], [0.2, 0.5, 0.3])

    def test_before_ranges(self):
        m = change(before_ranges=[[0.1, 0.2], [0.3, 0.4], [0.4, 0.6]])
        m.pop("before")
        r = diagnose([sample(change=m)])
        self.assertEqual(r["interval_checks"][0]["bounds"]["brier"]["verdict"], "lower_loss")
        self.assertEqual(r["rules"], [])
        self.assertEqual(
            diagnose([sample(change=dict(m, cutoffs=[-8, 7]))])["interval_checks"], []
        )

    def test_malformed_plans(self):
        for plan in (
            {"junk": True},
            {"periods": {}},
            {"rules": [trial(), trial()]},
            {"rules": [trial(amount=True)]},
            {"rules": [trial(high=0.1)]},
            {"rules": [trial(role="a")]},
            {"rules": [trial(wrong=1)]},
            {"periods": [{"name": "too late", "start": "2025-01-01T00:00:00Z"}]},
            {"rules": [dict(name="x", kind="smooth", amount=-0.2)]},
        ):
            with self.assertRaises(ValueError):
                diagnose([sample()], plan=plan)
        with self.assertRaises(ValueError):
            diagnose([sample(change=change())], plan=dict(rules=[trial("policy")]))
        for tags in ({"group": "foo"}, {"x": 3}, {"x": "(missing)"}):
            with self.assertRaises(ValueError):
                diagnose([sample(tags=tags)])

    def test_interval_geometry(self):
        for outcome in ("low", "middle", "high"):
            b = loss_bounds([[0, 1]] * 3, outcome)
            self.assertEqual(b["brier"]["minimum"], 0)
            self.assertAlmostEqual(b["brier"]["maximum"], 2 / 3)
            self.assertEqual(b["rps"]["minimum"], 0)
            self.assertEqual(b["rps"]["maximum"], 0.5 if outcome == "middle" else 1)
        for invalid in (
            [[0.4, 1]] * 3,
            [[0, 0.2]] * 3,
            [[0, float("inf")]] * 3,
            [[0, True]] * 3,
            [[1, 0]] * 3,
        ):
            with self.assertRaises(ValueError):
                loss_bounds(invalid, "middle")
        z = range_effect([[0, 0.1], [0.5, 0.7], [0.2, 0.5]], [0.5, 0.4, 0.1], "high")
        self.assertEqual(z["brier"]["verdict"], "higher_loss")
        with self.assertRaises(ValueError):
            range_effect([[0, 1]] * 3, [0.5] * 3, "low")

    def test_every_feasible_grid_point_lies_inside_bounds(self):
        rng = random.Random(37)
        for _ in range(80):
            nums = sorted([rng.randrange(21) for _ in range(2)])
            x = [nums[0], nums[1] - nums[0], 20 - nums[1]]
            limits = [[rng.randint(0, t) / 20, rng.randint(t, 20) / 20] for t in x]
            for role in ("low", "middle", "high"):
                bounds = loss_bounds(limits, role)
                for k, t in bounds.items():
                    for where in ("minimum", "maximum"):
                        p = t["at_" + where]
                        self.assertAlmostEqual(math.fsum(p), 1)
                        self.assertTrue(
                            all(a <= v <= b for (a, b), v in zip(limits, p, strict=True))
                        )
                        self.assertAlmostEqual(t[where], self.loss(k, p, role))
                for i in range(21):
                    for j in range(21 - i):
                        p = [i / 20, j / 20, (20 - i - j) / 20]
                        if not all(a <= v <= b for (a, b), v in zip(limits, p, strict=True)):
                            continue
                        for k, t in bounds.items():
                            value = self.loss(k, p, role)
                            self.assertTrue(t["minimum"] - 1e-12 <= value <= t["maximum"] + 1e-12)

    @staticmethod
    def loss(key, p, role):
        indicators = [int(k == role) for k in ["low", "middle", "high"]]
        if key == "brier":
            return sum((x - y) ** 2 for x, y in zip(p, indicators, strict=True)) / 3
        return sum((sum(p[:i]) - sum(indicators[:i])) ** 2 for i in [1, 2]) / 2

    def test_tie_pooling_and_reordering(self):
        obs = [(0.25, 1), (0.25, 0), (0.25, 1), (0.5, 1), (0.5, 0), (0.8, 1)]
        a = calibration_stability(obs)
        b = calibration_stability(reversed(obs))
        self.assertEqual(a["tied_groups"], 2)
        self.assertTrue(any(p["spread"] > 0 for p in a["points"]))
        self.assertEqual(
            [p["estimates"]["pooled"] for p in a["points"]],
            [p["estimates"]["pooled"] for p in b["points"]],
        )
        self.assertAlmostEqual(a["points"][0]["estimates"]["pooled"], 0.6)
        for bad in ([], [(False, 1)], [(0.1, 2)], [(0.3, False)]):
            with self.assertRaises(ValueError):
                calibration_stability(bad)

    def test_safe_html(self):
        evil = "</script><img src=x>"
        html = render_diagnosis(diagnose([sample(evil, tags={"<script>": "bad"})]))
        self.assertNotIn(evil, html)
        self.assertNotIn("/* RENDER */", html)
        self.assertNotIn("<!--DATA-->", html)
        with self.assertRaises(ValueError):
            render_diagnosis({})

    def test_three_verdicts_are_scored_on_the_same_records(self):
        archive = dict(known_at="2024-01-06T00:00:00Z", actual=5, original="b", revised="c")
        inputs = [sample("x", regrade=archive), sample("y", value=7)]
        d = diagnose(inputs, plan=dict(rules=[trial()]))
        pair = d["regrading"]["savings"][0]
        self.assertEqual(d["summary"]["scored"], 2)
        self.assertEqual(d["rules"][0]["summary"]["n"], 2)
        self.assertEqual(pair["n"], 1)
        self.assertEqual(pair["label_changes"], 1)
        self.assertEqual(pair["endpoint_changes"], 1)
        self.assertAlmostEqual(pair["primary"], pair["original"])
        self.assertGreater(pair["original"], 0)
        self.assertLess(pair["revised"], 0)
        self.assertAlmostEqual(pair["definition"] + pair["endpoint"], 0)
        loss = d["regrading"]["brier"]
        self.assertGreater(loss["definition"], 0)
        self.assertAlmostEqual(loss["original"], d["rows"][0]["brier"])

    def test_regrade_visibility_and_validation(self):
        archive = dict(known_at="2024-01-06T00:00:00Z", actual=123456, original="b", revised="c")
        for until in ["2024-01-02", "2024-01-05"]:
            d = diagnose([sample(regrade=archive)], as_of=until + "T00:00:00Z")
            self.assertIsNone(d["regrading"])
            self.assertNotIn("123456", json.dumps(d))
        for broken in [
            dict(archive, original="missing"),
            dict(archive, actual=True),
            dict(archive, known_at="2024-01-01T00:00:00Z"),
            {},
            False,
        ]:
            with self.assertRaises(ValueError):
                diagnose([sample(regrade=broken)])

    def test_example_illustrates_the_danger_of_a_changed_verdict(self):
        r, p = diagnosis_example()
        d = diagnose(r, plan=p)
        common = d["regrading"]["brier"]
        self.assertEqual(
            (common["n"], common["label_changes"], common["endpoint_changes"]), (171, 33, 15)
        )
        x = next(t for t in d["regrading"]["savings"] if t["name"] == "Transfer to on time")
        self.assertGreater(x["original"], 0)
        self.assertLess(x["revised"], 0)
        self.assertGreater(x["primary"], 0)

    def test_edge_stress_uses_two_paired_denominators(self):
        bounds = {"a": [-4, -2], "b": [-1, 1], "c": [4, 9]}
        rows = [
            sample("a", value=4, source_ranges=bounds),
            sample("b", value=2, source_ranges=bounds),
            sample("c", value=-2, source_ranges=bounds),
            sample("d", value=4),
        ]
        d = diagnose(rows, plan=dict(rules=[trial()]))
        s = d["range_stress"]
        self.assertEqual(d["summary"]["scored"], 4)
        self.assertEqual(s["brier"]["all"]["n"], 3)
        self.assertEqual(s["brier"]["covered"]["n"], 2)
        self.assertEqual(s["brier"]["all"]["changed"], 2)
        self.assertGreater(s["brier"]["all"]["edge"], s["brier"]["all"]["issued"])
        self.assertEqual([t.get("edge_winner") for t in d["rows"]], ["c", "b", "a", None])
        self.assertEqual(s["savings"][0]["all"]["n"], 3)
        self.assertGreater(s["savings"][0]["covered"]["issued"], 0)
        self.assertLess(s["savings"][0]["covered"]["edge"], 0)
        self.assertIsNone(diagnose(rows, as_of="2024-01-02T00:00:00Z")["range_stress"])

    def test_edge_stress_excludes_bad_bounds(self):
        bounds = {"a": [-4, 0], "b": [-1, 1], "c": [4, 9]}
        d = diagnose([sample(source_ranges=bounds), sample("b")])
        self.assertIsNone(d["range_stress"])
        self.assertEqual(d["summary"]["excluded"], 1)
        self.assertEqual(d["summary"]["scored"], 1)

    def test_outcome_contributions_reconcile_with_both_weights(self):
        g = [
            sample("A", cluster="first", value=-7),
            sample("B", cluster="first", value=-7),
            sample("C", cluster="different", value=8),
            sample("D", month=3, value=8),
        ]
        d = diagnose(g)
        early, gap, late = d["periods"]
        self.assertEqual(gap["calibration"], {})
        for p in (early, late):
            roles = p["calibration"]
            self.assertEqual(sum(z["hits"] for z in roles.values()), p["n"])
            self.assertAlmostEqual(sum(z["gap"] for z in roles.values()), 0)
            self.assertAlmostEqual(sum(z["contribution"] for z in roles.values()), p["brier"])
            self.assertAlmostEqual(
                sum(z["equal_cluster"]["contribution"] for z in roles.values()), p["event_brier"]
            )
        self.assertAlmostEqual(early["calibration"]["low"]["observed"], 2 / 3)
        self.assertAlmostEqual(early["calibration"]["low"]["equal_cluster"]["observed"], 0.5)
        self.assertAlmostEqual(early["calibration"]["low"]["gap"], 2 / 3 - 0.2)
        self.assertEqual(early["calibration"]["low"]["hits"], 2)

    def test_grouped_contributions_include_missing_tags(self):
        d = diagnose([sample("a", tags={"batch": "blue"}), sample("b", value=-7)])
        segments = next(t for t in d["dimensions"] if t["field"] == "batch")
        a, b = segments["groups"]
        self.assertEqual(a["name"], "(missing)")
        self.assertEqual(a["periods"][0]["calibration"]["low"]["observed"], 1)
        self.assertEqual(b["periods"][0]["calibration"]["low"]["observed"], 0)

    def test_cli(self):
        with (
            tempfile.TemporaryDirectory() as d,
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            folder = Path(d)
            src, plan, out, second, html = [
                str(folder / n) for n in ["in", "plan", "out", "out2", "report.html"]
            ]
            self.assertEqual(
                main(
                    [
                        "diagnose",
                        "--example",
                        "--save-input",
                        src,
                        "--save-plan",
                        plan,
                        "--json",
                        out,
                    ]
                ),
                0,
            )
            self.assertEqual(
                main(["diagnose", src, "--plan", plan, "--json", second, "--html", html]), 0
            )
            self.assertEqual(Path(out).read_bytes(), Path(second).read_bytes())
            self.assertEqual(main(["diagnose", src, "--html", html]), 2)
            self.assertEqual(main(["diagnose", src, "--as-of", "2000-01-01T00:00:00Z"]), 1)
            with Path(plan).open("w") as fp:
                fp.write('{"rules":[],"rules":[]}')
            self.assertEqual(main(["diagnose", src, "--plan", plan]), 2)
