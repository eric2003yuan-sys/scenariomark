import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from scenariomark import compare_csv
from scenariomark.cli import main

P = "event_id,event_date,p_low,p_mid,p_high"
Z = "event_id,event_date,actual"
A = "one,2026-01-10,.6,.3,.1"
B = "one,2026-01-10,.1,.3,.6"
OBS = "one,2026-01-10,-2"


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.a = self.write("a", P, A)
        self.b = self.write("b", P, B)
        self.obs = self.write("obs", Z, OBS)

    def write(self, name, *lines):
        path = self.folder / name
        path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
        return path

    def compare(self, **kw):
        return compare_csv(self.a, self.b, self.obs, low=-2, high=6, **kw)

    def test_shared_only(self):
        self.write("a", P, A, A.replace("one", "A only"))
        self.write("b", P, B, B.replace("one", "B only"))
        r = self.compare()
        s = r["summary"]
        self.assertEqual((s["events"], s["paired"], s["excluded"]), (3, 1, 2))
        self.assertEqual(s["coverage"]["a"], 0.5)
        self.assertEqual(s["flags"]["top_changed"], 1)
        self.assertAlmostEqual(s["rps"]["a"], 0.085)
        self.assertAlmostEqual(s["rps"]["b"], 0.585)
        self.assertAlmostEqual(s["rps"]["delta"], 0.5)
        self.assertEqual(s["sample_status"], "INSUFFICIENT DATA")
        self.assertEqual(s["exclusions"]["outcome.missing"], 2)
        self.assertEqual(r["events"][2]["selected_lines"]["a"], 2)

    def test_cutoffs(self):
        for actual, role in [(-2, "low"), (-1, "middle"), (6, "high")]:
            self.write("obs", Z, f"one,2026-01-10,{actual}")
            self.assertEqual(self.compare()["events"][0]["a"]["role"], role)
        for low, high in [(1, 1), (5, 4), (None, 3), (-2, float("inf"))]:
            with self.assertRaises(ValueError):
                compare_csv(self.a, self.b, self.obs, low=low, high=high)
        with self.assertRaises(ValueError):
            self.compare(allow_rounding="false")

    def test_conflicting_truth_excludes_both(self):
        c = self.write("check", Z, "one,2026-01-10,4")
        r = self.compare(check_outcomes=c)
        self.assertEqual(r["summary"]["exclusions"], {"outcome_conflict": 1})
        self.assertIsNone(r["summary"]["rps"]["a"])
        self.assertNotIn("b", r["events"][0])
        self.write("check", Z, OBS)
        self.assertEqual(self.compare(check_outcomes=c)["summary"]["paired"], 1)

    def test_omitted_verification(self):
        c = self.write("check", Z)
        self.assertEqual(
            self.compare(check_outcomes=c)["summary"]["exclusions"], {"check.missing": 1}
        )

    def test_all_zero_rows_and_pending(self):
        for file, header in [("a", P), ("b", P), ("obs", Z)]:
            self.write(file, header)
        s = self.compare()["summary"]
        self.assertEqual(s["events"], 0)
        self.assertIsNone(s["coverage"]["b"])
        self.assertIsNone(s["brier"]["delta"])

    def test_dates(self):
        self.write("a", P, A.replace("01-10", "01-09"))
        self.assertEqual(self.compare()["summary"]["flags"]["date_mismatch"], 1)
        self.assertEqual(self.compare(match_date=True)["summary"]["paired"], 0)

    def test_rescale_opt_in_and_provenance(self):
        self.write("b", P, "one,2026-01-10,.1000,.3000,.5999")
        self.assertEqual(self.compare()["summary"]["exclusions"], {"b.probability_sum": 1})
        result = self.compare(allow_rounding=True)
        row = result["events"][0]["history"]["b"][0]
        self.assertEqual(row["raw"][2], ".5999")
        self.assertAlmostEqual(row["probabilities"][2], 0.5999 / 0.9999)
        self.assertTrue(row["adjusted"])
        self.assertEqual(result["summary"]["paired"], 1)

    def test_errors_across_sources(self):
        self.write("a", P, A, A, "two,2026-01-31,0,-1,2", "three,2026-02-29,1,0,0")
        self.write("b", P, "one,2026-01-10,0.1,0.2,0.70001", "two,2026-01-31,0,0,0")
        self.write("obs", Z, "one,2026-01-10,NaN")
        s = self.compare(allow_rounding=True)["summary"]
        for issue in (
            "a.duplicate",
            "a.invalid_date",
            "b.missing",
            "outcome.missing",
            "a.invalid_probability",
            "b.probability_sum",
            "outcome.invalid_actual",
        ):
            self.assertIn(issue, s["exclusions"])
        self.assertEqual(s["paired"], 0)
        self.assertEqual(s["exclusions"]["b.probability_sum"], 2)

    def test_csv_quoted_and_unicode(self):
        for filename, header, body in [("a", P, A), ("b", P, B), ("obs", Z, OBS)]:
            self.write(filename, header, "", body.replace("one", '"café,one"'))
        event = self.compare()["events"][0]
        self.assertEqual((event["event_id"], event["selected_lines"]["a"]), ("café,one", 3))

    def test_unreadable_inputs(self):
        for lines in [
            ("x", A),
            (P, "a,b"),
            (P, 'a,"unterminated'),
            (P, A[3:]),
            (P, A.replace("one", " a")),
        ]:
            self.write("a", *lines)
            with self.assertRaises(ValueError):
                self.compare()
        self.write("a", P, A)
        with self.assertRaisesRegex(ValueError, "issued_at"):
            self.compare(as_of="2026-01-02T00:00:00Z")

    def timed(self):
        for k, item in (("a", A), ("b", B)):
            self.write(k, P + ",issued_at", item + ",2026-01-01T00:00:00Z")
        self.write("obs", Z + ",resolved_at", OBS + ",2026-01-11T00:00:00Z")

    def test_latest_eligible_version_without_leakage(self):
        self.timed()
        self.write("a", P + ",issued_at", B + ",2026-01-02T00:00:00Z", A + ",2026-01-01T00:00:00Z")
        self.write(
            "obs",
            Z + ",resolved_at",
            OBS + ",2026-01-11T00:00:00Z",
            "one,2026-01-10,998877,2026-01-13T00:00:00Z",
        )
        snap = self.compare(as_of="2026-01-10T19:00:00-05:00")
        self.assertEqual(snap["events"][0]["selected_lines"]["a"], 2)
        self.assertNotIn("998877", json.dumps(snap))
        self.assertEqual(snap["events"][0]["a"]["winner"], "low")
        self.assertEqual(self.compare()["events"][0]["a"]["winner"], "high")
        before = self.compare(as_of="2026-01-01T00:00:00Z")
        self.assertEqual(before["summary"]["excluded"], 1)
        self.assertEqual(len(before["events"][0]["history"]["a"]), 1)
        self.assertEqual(before["events"][0]["history"]["outcome"], [])

    def test_tied_version_and_late_forecast(self):
        self.timed()
        self.write("a", P + ",issued_at", A + ",2026-01-10T19:00:00-05:00")
        self.write(
            "b", P + ",issued_at", A + ",2026-01-09T08:00:00Z", B + ",2026-01-09T09:00:00+01:00"
        )
        self.assertEqual(self.compare()["summary"]["exclusions"], {"a.late": 1, "b.duplicate": 1})

    def test_no_fallback_when_newest_is_bad(self):
        self.timed()
        self.write(
            "a",
            P + ",issued_at",
            A + ",2026-01-01T00:00:00Z",
            "one,2026-01-10,0,0,0,2026-01-08T00:00:00Z",
        )
        self.assertEqual(self.compare()["summary"]["exclusions"], {"a.probability_sum": 1})

    def test_correction_does_not_reopen_forecast_window(self):
        self.timed()
        self.write("a", P + ",issued_at", A + ",2026-01-12T00:00:00Z")
        self.write(
            "obs",
            Z + ",resolved_at",
            OBS + ",2026-01-11T00:00:00Z",
            "one,2026-01-10,5,2026-01-13T00:00:00Z",
        )
        result = self.compare()
        self.assertEqual(result["events"][0]["selected_lines"]["outcome"], 3)
        self.assertEqual(result["summary"]["exclusions"], {"a.late": 1})

    def test_preserve_outputs_and_exit_codes(self):
        target = self.folder / "audit.json"
        cmd = [
            "compare",
            str(self.a),
            str(self.b),
            str(self.obs),
            "--low",
            "-2",
            "--high",
            "6",
            "--require-complete",
        ]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(cmd), 0)
            self.write("obs", Z)
            self.assertEqual(main(cmd + ["--json", str(target)]), 1)
            self.assertEqual(main(cmd + ["--json", str(target)]), 2)
            self.assertEqual(json.loads(target.read_text())["summary"]["excluded"], 1)
