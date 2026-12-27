import contextlib
import copy
import io
import json
import random
import tempfile
import unittest
from pathlib import Path

from scenariomark import audit, demo_records, render_review, review
from scenariomark.cli import main


def record(key="a", *, i=1, values=(-4, 0, 5), probs=(0.1, 0.2, 0.7), **extras):
    return dict(
        id=key,
        issued_at=f"2025-01-{i:02}T10:00:00Z",
        scenarios=[
            dict(label=k, target=v, probability=p)
            for k, v, p in zip("ABC", values, probs, strict=True)
        ],
        **extras,
    )


def settled(key="a", *, outcome=-5, **extras):
    return record(key, actual=outcome, resolved_at="2025-02-01T12:00:00+00:00", **extras)


def reference(**changes):
    q = dict(low=0.2, middle=0.2, high=0.6, as_of="2024-12-31T00:00:00Z")
    return dict(q, **changes)


def first(x, **options):
    return review([x], **options)["rows"][0]


class ReviewTests(unittest.TestCase):
    def test_compatible_with_plain_audit(self):
        records = demo_records()
        initial = copy.deepcopy(records)
        result = review(records)
        other = audit(records)
        self.assertEqual(records, initial)
        for metric in ("brier", "rps"):
            self.assertAlmostEqual(result["summary"]["scores"][metric], other["summary"][metric])
        self.assertEqual(result["summary"]["pending"], 4)
        self.assertEqual(result["summary"]["scored"], 240)
        self.assertEqual(result["summary"]["sample_status"], "DESCRIPTIVE")
        self.assertAlmostEqual(
            sum(r["realized"] for r in result["summary"]["calibration"].values()), 1
        )

    def test_malformed_records(self):
        for data in (
            [],
            [{}],
            [None],
            [record(), record()],
            [record(unexpected="value")],
            [record(actual=5)],
            [record(resolved_at="2025-02-01T00:00:00Z")],
            [record(direction="sideways")],
            [record(stored={"brier": 0.1})],
            [record(middle_label=4)],
            [settled(unavailable="proxy")],
            [settled(stored={"loss": 0})],
            [settled(checkpoint={})],
            [dict(settled(), resolved_at="2024-12-31T11:00:00Z")],
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                review(data)
        for options in (dict(gap=0), dict(gap=2), dict(direction_tolerance=-1), dict(gap=True)):
            with self.assertRaises(ValueError):
                review([record()], **options)

    def test_invalid_rows_are_counted(self):
        for raw in (
            [],
            None,
            "abc",
            [1, 2, 3],
            [None] * 3,
            [{"key": 1}] * 3,
            [record()["scenarios"][0]] * 3,
        ):
            r = first(dict(settled(), scenarios=raw))
            self.assertEqual(r["status"], "excluded")
            self.assertIn("invalid_scenarios", r["checks"])
            self.assertNotIn("brier", r)

    def test_declared_middle_is_material(self):
        r = first(settled(values=(-8, 13, -12), middle_label="B"))
        self.assertIn("middle_mismatch", r["checks"])
        self.assertEqual(r["status"], "excluded")
        self.assertEqual(r["supplied"][1]["target"], 13)
        self.assertEqual(first(settled(values=(-8, 13, -12)))["status"], "scored")

    def test_ties_and_mass(self):
        x = first(settled(values=(2, 2, 5), probs=(0.2, 0.2, 0.7)))
        self.assertEqual(set(x["checks"]), {"probability_sum", "tied_targets"})

    def test_input_is_separate_from_outcomes(self):
        r = settled(
            reference=reference(),
            direction="down",
            stored={"brier": 0.1},
            checkpoint=dict(at="2025-01-02T00:00:00Z", value=2),
        )
        a = review([r])
        b = review([dict(r, actual=5)])
        self.assertEqual(a["input_queue"], b["input_queue"])
        self.assertEqual(a["rows"][0]["checks"], b["rows"][0]["checks"])
        self.assertEqual(
            set(a["rows"][0]["observations"]),
            {"rare_outcome", "confident_miss", "stored_mismatch", "checkpoint_flip"},
        )
        self.assertIn("direction_conflict", a["rows"][0]["checks"])

    def test_pending_has_no_future_leak(self):
        x = settled(
            outcome=123456, stored={"rps": 0}, checkpoint=dict(at="2025-01-04T00:00:00Z", value=99)
        )
        result = review([x, record("future", i=9, direction="up")], as_of="2025-01-02T00:00:00Z")
        self.assertNotIn("123456", json.dumps(result))
        row = result["rows"][0]
        self.assertEqual(row["status"], "pending")
        self.assertNotIn("checkpoint", row)
        self.assertNotIn("stored", row)
        self.assertEqual(result["summary"]["total"], 1)
        self.assertEqual(review([x], as_of="2024-01-01T00:00:00Z")["rows"], [])

    def test_ranking_and_exact_gap(self):
        x = record(reference=reference())
        y = record("b", reference=reference(low=0.8, high=0))
        result = review([x, y])
        self.assertEqual(result["input_queue"], ["b", "a"])
        self.assertEqual(result["outcome_queue"], [])
        self.assertNotIn("reference_gap", first(x, gap=0.2)["checks"])
        self.assertEqual(result["summary"]["paired"]["n"], 0)

    def test_refusal_to_use_late_or_bad_reference(self):
        for q, why in (
            (reference(as_of="2025-01-02T00:00:00Z"), "reference_late"),
            (reference(low=0.1), "reference_invalid"),
            (reference(low=-0.1), "reference_invalid"),
            ({"unexpected": 1}, "reference_invalid"),
            (reference(as_of="yesterday"), "reference_invalid"),
        ):
            x = first(settled(reference=q))
            self.assertEqual(x["checks"], [why])
            self.assertNotIn("reference_brier", x)
            self.assertEqual(x["status"], "scored")

    def test_paired_trial_only_uses_comparable_records(self):
        r = review(
            [
                settled(reference=reference()),
                settled("b", outcome=5, reference=reference()),
                settled("c", outcome=0),
                record("d", reference=reference()),
            ]
        )
        s = r["summary"]["paired"]
        self.assertEqual((s["n"], s["helped"], s["hurt"]), (2, 1, 1))
        self.assertEqual(s["flagged"], 2)
        self.assertEqual(s["sample_status"], "INSUFFICIENT DATA")
        row = r["rows"][0]
        self.assertAlmostEqual(row["review_brier"], (0.85**2 + 0.2**2 + 0.65**2) / 3)
        self.assertAlmostEqual(row["review_rps"], (0.85**2 + 0.65**2) / 2)
        off = first(settled(reference=reference()), gap=0.15)
        self.assertEqual(off["brier"], off["review_brier"])

    def test_unavailable_endpoint(self):
        x = first(record(unavailable="unconfirmed price", direction="down"))
        self.assertEqual(x["status"], "excluded")
        self.assertIn("direction_conflict", x["checks"])
        self.assertIn("unavailable", x["checks"])

    def test_groups_and_opposing_calls(self):
        x = [
            record("1", event_id="event", direction="up"),
            record("2", event_id="event", direction="down", i=3),
            record("3", event_id="event", group="B", direction="up"),
        ]
        r = review(x)
        self.assertEqual(r["summary"]["checks"]["opposing_calls"], 2)
        self.assertNotIn("same_event", r["groups"]["B"]["checks"])
        self.assertNotIn(
            "opposing_calls", review(x, as_of="2025-01-02T12:00:00Z")["summary"]["checks"]
        )

    def test_scale_uses_only_earlier_events(self):
        earlier = [record(str(i), i=i) for i in range(1, 11)]
        suspect = record("x", i=12, values=(-0.04, 0, 0.05))
        later = record("a", i=15, values=(-0.04, 0, 0.05))
        self.assertIn("scale_jump", review([suspect] + earlier + [later])["rows"][10]["checks"])
        self.assertNotIn("scale_jump", review(earlier[:-1] + [suspect])["summary"]["checks"])
        self.assertNotIn(
            "scale_jump",
            review([dict(x, event_id="shared") for x in earlier] + [suspect])["summary"]["checks"],
        )
        self.assertNotIn(
            "scale_jump",
            review([dict(x, issued_at=suspect["issued_at"]) for x in earlier] + [suspect])[
                "summary"
            ]["checks"],
        )
        self.assertNotIn(
            "scale_jump", review(earlier + [dict(suspect, group="other")])["summary"]["checks"]
        )

    def test_source_evidence(self):
        x = record(
            values=(-0.04, 0, 0.05), source_ranges={"A": [-5, -3], "B": [-1, 1], "C": [4, 6]}
        )
        r = first(x)
        self.assertEqual(r["candidate_factor"], 100)
        self.assertEqual(r["status"], "excluded")
        self.assertEqual(r["scenarios"][0]["target"], -0.04)
        self.assertEqual(r["outside_labels"], ["A", "C"])
        self.assertEqual(
            first(dict(x, source_ranges={"A": [-1, -3]}))["checks"], ["source_invalid"]
        )
        self.assertIn(
            "overlap", first(record(source_ranges=dict(A=[-5, 0], B=[0, 1], C=[4, 5])))["checks"]
        )
        self.assertEqual(
            first(record(source_ranges=dict(A=[-5, -4], B=[0, 0], C=[4, 5])))["checks"], []
        )
        self.assertEqual(
            first(record(values=(-400, 0, 500), source_ranges=x["source_ranges"]))[
                "candidate_factor"
            ],
            0.01,
        )

    def test_stored_rounding_and_time(self):
        x = settled()
        r = first(x)
        for k in ("brier", "rps"):
            self.assertNotIn(
                "stored_mismatch", first(dict(x, stored={k: round(r[k], 4)}))["observations"]
            )
        with self.assertRaises(ValueError):
            first(settled(checkpoint=dict(at=x["resolved_at"], value=-1)))

    def test_order_independent_results(self):
        data = demo_records()
        before = review(data)
        random.Random(9).shuffle(data)
        self.assertEqual(before, review(data))

    def test_render_untrusted_labels(self):
        r = review([record("</script><img onerror=bad>", group="__proto__")])
        html = render_review(r)
        self.assertNotIn("</script><img", html)
        self.assertIn("u003c", html)
        with self.assertRaises(ValueError):
            render_review({})

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            src = base / "in.jsonl"
            target = base / "out.json"
            html = base / "out.html"
            src.write_text(json.dumps(settled()), encoding="utf-8")
            args = ["review", str(src), "--json", str(target), "--html", str(html)]
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(main(args), 0)
                self.assertEqual(main(args), 2)
                self.assertEqual(main(["review", str(src), "--as-of", "2024-01-01T00:00:00Z"]), 1)
                self.assertEqual(main(["review", str(src), "--gap", "-2"]), 2)
            self.assertEqual(json.loads(target.read_text())["summary"]["scored"], 1)
            self.assertIn("Forecast review", html.read_text())

    def test_intervals_separate_infeasibility_from_midpoints(self):
        x = record(
            probs=(0.3, 0.4, 0.35),
            probability_ranges={"A": [0.2, 0.4], "B": [0.3, 0.5], "C": [0.3, 0.4]},
        )
        self.assertEqual(first(x)["checks"], ["probability_sum", "midpoint_sum"])
        y = first(record(probability_ranges={"A": [0.4, 0.5], "B": [0.4, 0.6], "C": [0.65, 0.7]}))
        self.assertIn("probability_infeasible", y["checks"])
        self.assertEqual(y["outside_probabilities"], ["A", "B"])
        self.assertEqual(y["status"], "excluded")
        exact = {"A": [0.1, 0.1], "B": [0.2, 0.2], "C": [0.7, 0.7]}
        self.assertEqual(first(settled(probability_ranges=exact))["status"], "scored")
        for bad in (None, [0, -0.1], [0.4, 0.3], [1, 1.2], True, [False, 1], ["0", 1]):
            r = first(record(probability_ranges=dict(exact, A=bad)))
            self.assertIn("probability_ranges_invalid", r["checks"])

    def test_literal_ranges_do_not_replace_outcome_rule(self):
        evidence = {"A": [-5, -2], "B": [-1, 1], "C": [2, 6]}
        r = first(settled(outcome=3, source_ranges=evidence))
        self.assertEqual(r["matching_ranges"], ["C"])
        self.assertTrue(r["winner"] == "B" and "range_miss" in r["observations"])
        missed = first(settled(outcome=12, source_ranges=evidence))
        self.assertIn("range_uncovered", missed["observations"])
        self.assertNotIn("matching_ranges", first(record(source_ranges=evidence)))

    def test_equal_event_weights(self):
        rows = [settled(str(i), event_id="same") for i in range(4)]
        result = review(rows + [settled("x", outcome=7)])
        summary = result["summary"]
        self.assertEqual(summary["scored_events"], 2)
        for k in ("brier", "rps"):
            expected = (result["rows"][0][k] + result["rows"][-1][k]) / 2
            self.assertAlmostEqual(summary["equal_event_scores"][k], expected)
            self.assertNotEqual(summary["scores"][k], expected)

    def test_revision_delta_requires_alignment(self):
        old = settled("old", event_id="e")
        new = settled("new", event_id="e", i=2, probs=(0.8, 0.1, 0.1))
        r = review([new, old])["rows"][1]
        self.assertEqual("old", r["earlier"]["id"])
        self.assertAlmostEqual(r["earlier"]["probability_delta"][0], 0.7)
        self.assertLess(r["score_delta"]["brier"], 0)
        hidden = review([old, new], as_of="2025-01-03T00:00:00Z")["rows"][1]
        self.assertNotIn("score_delta", hidden)
        self.assertEqual(r["earlier"], hidden["earlier"])
        late = dict(new, issued_at="2025-02-01T12:00:00Z", resolved_at="2025-02-02T00:00:00Z")
        self.assertIn("known_result", review([old, late])["rows"][1]["observations"])
        different = review([old, dict(new, actual=0)])["rows"][1]
        self.assertIn("outcome_conflict", different["observations"])
        self.assertNotIn("score_delta", different)
        changed = review([old, settled("c", i=4, event_id="e", values=(-3, 0, 5))])["rows"][1]
        self.assertIn("boundary_change", changed["checks"])
        self.assertNotIn("probability_delta", changed["earlier"])
        self.assertNotIn("score_delta", changed)

    def test_identical_issue_time_is_never_a_revision(self):
        rows = [record(str(i), i=i) for i in range(1, 11)]
        rows.extend(
            [
                record("a", i=11, event_id="z"),
                record("b", i=11, event_id="z", values=(-1, 0, 1)),
                record("c", i=12, event_id="z"),
            ]
        )
        self.assertEqual(review(rows), review(reversed(rows)))
        self.assertNotIn("earlier", review(rows)["rows"][-1])

    def test_fixture(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "review.jsonl"
        r = review([json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()])
        s = r["summary"]
        self.assertEqual((s["scored"], s["pending"], s["excluded"]), (5, 1, 4))
        self.assertEqual((s["paired"]["helped"], s["paired"]["hurt"]), (1, 1))
        self.assertEqual(s["checks"]["midpoint_sum"], 1)
        self.assertEqual(s["observations"]["range_miss"], 1)
        self.assertIn("score_delta", r["rows"][3])

    def test_input_only_discards_endpoint_metadata(self):
        target = record("m", unavailable="unusable endpoint")
        other = settled(
            "x",
            outcome=987654,
            stored={"rps": 0.4},
            checkpoint={"at": "2025-01-02T00:00:00Z", "value": 4},
        )
        result = review([target, other], inputs_only=True)
        self.assertEqual(result, review([record("m"), record("x")], inputs_only=True))
        self.assertTrue(result["inputs_only"])
        self.assertEqual(result["summary"]["pending"], 2)
        self.assertNotIn("987654", json.dumps(result))
        self.assertEqual(result["outcome_queue"], [])
        with self.assertRaises(ValueError):
            review([target], inputs_only=1)

    def test_require_valid_still_reports_blocked_rows(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            f = Path(tmp) / "in.jsonl"
            report = Path(tmp) / "out.json"
            f.write_text(
                json.dumps(record("one"))
                + "\n"
                + json.dumps(record("two", unavailable="missing")),
                encoding="utf-8",
            )
            self.assertEqual(main(["review", str(f), "--require-valid", "--json", str(report)]), 1)
            self.assertEqual(json.loads(report.read_text())["summary"]["excluded"], 1)
            self.assertEqual(main(["review", str(f), "--inputs-only", "--require-valid"]), 0)

    def test_repeated_rows_do_not_create_new_events(self):
        rows = [settled(str(i), event_id="x", reference=reference()) for i in range(205)]
        s = review(rows)["summary"]
        self.assertEqual(s["scored_events"], 1)
        self.assertEqual(s["paired"]["events"], 1)
        self.assertEqual(s["sample_status"], "INSUFFICIENT DATA")
        self.assertEqual(s["paired"]["sample_status"], "INSUFFICIENT DATA")

    def test_midpoint_candidate_never_replaces_a_forecast(self):
        rows = [
            (
                (0.285, 0.435, 0.325),
                [[0.23, 0.34], [0.39, 0.48], [0.26, 0.39]],
                [0.27, 0.42, 0.31],
            ),
            ((0.4, 0.45, 0.25), [[0.4, 0.4], [0.35, 0.55], [0.15, 0.35]], [0.4, 0.4, 0.2]),
            ((0.4, 0.35, 0.15), [[0.4, 0.4], [0.3, 0.4], [0.1, 0.2]], [0.4, 0.4, 0.2]),
            ((0.125, 0.5, 0.275), [[0.12, 0.13], [0.4, 0.6], [0.15, 0.4]], [0.13, 0.5475, 0.3225]),
        ]
        for probs, bounds, expected in rows:
            x = settled(probs=probs, probability_ranges=dict(zip("ABC", bounds, strict=True)))
            raw = copy.deepcopy(x)
            r = first(x)
            self.assertEqual(x, raw)
            self.assertEqual(r["status"], "excluded")
            self.assertNotIn("brier", r)
            cand = r["midpoint_candidate"]
            self.assertEqual(cand, first(x, inputs_only=True)["midpoint_candidate"])
            self.assertAlmostEqual(sum(cand.values()), 1)
            for label, v in zip("ABC", expected, strict=True):
                self.assertAlmostEqual(cand[label], v)
        bad = record(probs=(0.25, 0.25, 0.25), probability_ranges={k: [0.2, 0.30] for k in "ABC"})
        self.assertIn("probability_infeasible", first(bad)["checks"])
        self.assertNotIn("midpoint_candidate", first(bad))

    def test_random_midpoint_candidates_respect_every_interval(self):
        rng = random.Random(814)
        for _ in range(250):
            v = [rng.random() for _ in range(3)]
            target = [x / sum(v) for x in v]
            bounds = {
                k: [max(0, x - rng.random() / 4), min(1, x + rng.random() / 4)]
                for k, x in zip("ABC", target, strict=True)
            }
            mid = {k: (a + b) / 2 for k, (a, b) in bounds.items()}
            r = first(record(probs=tuple(mid.values()), probability_ranges=bounds))
            cand = r["midpoint_candidate"]
            self.assertAlmostEqual(sum(cand.values()), 1)
            for k, (a, b) in bounds.items():
                self.assertTrue(a <= cand[k] <= b)
            free = [cand[k] - mid[k] for k, (a, b) in bounds.items() if a < cand[k] < b]
            for diff in free:
                for k, (a, b) in bounds.items():
                    self.assertAlmostEqual(max(a, min(b, mid[k] + diff)), cand[k])

    def test_example_available_in_wheel(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            sample = path / "deliveries.jsonl"
            html = path / "review.html"
            here = Path(__file__).resolve().parents[1]
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(
                    main(
                        ["review", "--example", "--html", str(html), "--save-input", str(sample)]
                    ),
                    0,
                )
                self.assertEqual(main(["review", "--example", "--save-input", str(sample)]), 2)
                self.assertEqual(main(["review", str(sample), "--save-input", str(html)]), 2)
                self.assertEqual(
                    main(["review", str(sample), "--inputs-only", "--require-valid"]), 1
                )
                for args in (["review"], ["review", "--example", str(sample)]):
                    with self.assertRaises(SystemExit) as raised:
                        main(args)
                    self.assertEqual(raised.exception.code, 2)
            self.assertEqual(sample.read_bytes(), (here / "examples/review.jsonl").read_bytes())
            self.assertIn("ETA-06", html.read_text(encoding="utf-8"))
