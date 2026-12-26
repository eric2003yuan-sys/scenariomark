import copy
import json
import unittest

from scenariomark import audit, demo_records, read_jsonl
from scenariomark.analysis import _curve, _decompose


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = demo_records()

    def test_as_of_avoids_future_information(self):
        data = audit(self.records, as_of="2026-01-02T09:00:00Z")
        self.assertEqual((data["summary"]["resolved"], data["summary"]["pending"]), (1, 1))
        self.assertEqual(set(data["pending"][0]), {"id", "issued_at", "scenarios"})
        self.assertNotIn("ETA-003", json.dumps(data))
        self.assertEqual(data["summary"]["sample_status"], "INSUFFICIENT DATA")
        self.assertEqual(data["calibration"]["count"], 3)

    def test_equivalent_offsets_and_exact_cutoff(self):
        records = self.records[:2]
        first = audit(records, as_of="2026-01-01T15:00:00-05:00")
        second = audit(records, as_of="2026-01-01T20:00:00Z")
        self.assertEqual(first, second)
        self.assertEqual(len(first["rows"]), 1)
        self.assertEqual(
            audit(records, as_of="2026-01-01T19:59:59.999999Z")["summary"]["pending"], 1
        )

    def test_future_outcomes_do_not_change_snapshot(self):
        rows = copy.deepcopy(self.records[:5])
        before = audit(rows, as_of="2026-01-03T08:00:00Z")
        for row in rows[2:]:
            row["actual"] = 100
        self.assertEqual(before, audit(rows, as_of="2026-01-03T08:00:00Z"))

    def test_empty_snapshot(self):
        for data in (audit(self.records[-4:]), audit(self.records, as_of="2024-01-01T00:00:00Z")):
            self.assertIsNone(data["summary"]["brier"])
            self.assertIsNone(data["summary"]["ece"])
            self.assertIsNone(data["decomposition"])
            self.assertIsNone(data["drift"]["delta"])
            self.assertEqual(data["calibration"]["bins"], [])

    def test_validation(self):
        row = self.records[0]
        for altered in [
            dict(row, actual=None),
            dict(row, resolved_at=None),
            dict(row, id=""),
            dict(row, foo=42),
            dict(row, issued_at=row["resolved_at"]),
            dict(row, scenarios={}),
            dict(row, scenarios=[{}]),
            dict(row, scenarios=[None]),
            dict(row, issued_at="2026-01-01"),
            dict(row, resolved_at="2026-02-30T08:00:00Z"),
        ]:
            with self.assertRaisesRegex(ValueError, "record 1"):
                audit([altered])
        with self.assertRaisesRegex(ValueError, "duplicate id"):
            audit([row, row])
        with self.assertRaises(ValueError):
            audit([])
        for opts in (
            dict(window=0),
            dict(window=False),
            dict(bins=101),
            dict(bins=2.2),
            dict(bins=1),
        ):
            with self.assertRaises(ValueError):
                audit([row], **opts)

    def test_json_lines(self):
        self.assertEqual(list(read_jsonl(["\n", json.dumps(self.records[0])])), [self.records[0]])
        for line in ('{"a":1,"a":2}', '{"a":{"b":0,"b":1}}', "[]", "{"):
            with self.assertRaisesRegex(ValueError, "line 2"):
                list(read_jsonl(["\n", line]))

    def test_order_and_no_mutation(self):
        items = copy.deepcopy(self.records)
        self.assertEqual(audit(items), audit(reversed(items)))
        self.assertEqual(items, self.records)

    def test_drift_uses_disjoint_history(self):
        report = audit(self.records[:10], window=3)
        before = audit(self.records[:7])
        recent = audit(self.records[7:10])
        d = report["drift"]
        self.assertEqual(d["history_count"], 7)
        self.assertAlmostEqual(d["history_brier"], before["summary"]["brier"])
        self.assertAlmostEqual(d["recent_brier"], recent["summary"]["brier"])
        self.assertAlmostEqual(d["delta"], d["recent_brier"] - d["history_brier"])
        self.assertIsNone(audit(self.records[:5], window=3)["drift"]["delta"])

    def test_uniform_reference(self):
        row = self.records[0]
        for value, ref in [(0, 1 / 9), (-100, 5 / 18), (100, 5 / 18)]:
            data = audit([dict(row, actual=value)])["summary"]
            self.assertAlmostEqual(data["uniform_rps"], ref)
            self.assertAlmostEqual(data["uniform_brier"], 2 / 9)

    def test_series_and_groups(self):
        report = audit(self.records)
        self.assertEqual(report["summary"]["resolved"], 240)
        self.assertEqual(report["summary"]["pending"], 4)
        self.assertEqual(report["summary"]["sample_status"], "DESCRIPTIVE")
        self.assertEqual(report["calibration"]["count"], 720)
        for role in ["low", "middle", "high"]:
            self.assertEqual(report["by_role"][role]["count"], 240)
        self.assertEqual(report["rows"][-1]["winner"], "A")
        self.assertGreater(report["drift"]["delta"], 0)


class CalibrationTests(unittest.TestCase):
    def test_edges_and_weighted_gap(self):
        data = _curve([(0, 0), (0.3, 0), (0.31, 1), (1, 1)], 10)
        self.assertEqual([b["count"] for b in data["bins"]], [1, 2, 1])
        self.assertEqual(data["bins"][1]["lower"], 0.3)
        self.assertAlmostEqual(data["ece"], (0.5 - 0.305) / 2)

    def test_tied_forecasts(self):
        pairs = [(0.5, 0), (0.5, 1)]
        self.assertEqual(_decompose(pairs), _decompose(pairs[::-1]))
        self.assertEqual(
            _decompose(pairs), dict(miscalibration=0, discrimination=0, uncertainty=0.25)
        )

    def test_pooled_adjacent_violators(self):
        pairs = [(0.1, 1), (0.2, 1), (0.4, 0), (0.5, 0)]
        result = _decompose(pairs)
        self.assertEqual(result["discrimination"], 0)
        self.assertAlmostEqual(result["miscalibration"], (0.81 + 0.64 + 0.16 + 0.25) / 4 - 0.25)

    def test_exact_decomposition(self):
        r = audit(demo_records())
        dec = r["decomposition"]
        self.assertAlmostEqual(
            dec["miscalibration"] - dec["discrimination"] + dec["uncertainty"],
            r["summary"]["brier"],
        )
