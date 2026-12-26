import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from scenariomark import audit, demo_records, render_html
from scenariomark.cli import main


class CLITests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def run_cli(self, *args, expected=0):
        with (
            contextlib.redirect_stdout(io.StringIO()) as out,
            contextlib.redirect_stderr(io.StringIO()) as err,
        ):
            code = main([str(a) for a in args])
        self.assertEqual(code, expected, err.getvalue())
        return err.getvalue() if expected else out.getvalue()

    def test_demo_roundtrip(self):
        src = self.root / "demo.jsonl"
        html = self.root / "demo.html"
        target = self.root / "result.json"
        output = self.run_cli("demo", "--save-input", src, "--html", html, "--lang", "en")
        self.assertIn("Synthetic", output)
        self.assertIn('<html lang="en">', html.read_text(encoding="utf-8"))
        summary = self.run_cli("audit", src, "--json", target)
        report = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(summary), report["summary"])
        self.assertEqual(report, audit(demo_records()))

    def test_options(self):
        target = self.root / "audit.json"
        self.run_cli(
            "demo",
            "--json",
            target,
            "--as-of",
            "2026-01-03T21:00:00Z",
            "--bins",
            "4",
            "--window",
            "1",
        )
        x = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(x["bin_count"], 4)
        self.assertEqual(x["drift"]["history_count"], 2)
        self.assertEqual(x["summary"]["resolved"], 3)

    def test_existing_and_duplicate_paths(self):
        target = self.root / "target"
        safe = self.root / "safe"
        target.write_text("keep", encoding="utf-8")
        self.assertIn("exists", self.run_cli("demo", "--json", target, "--html", safe, expected=2))
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")
        self.assertIn("distinct", self.run_cli("demo", "--json", safe, "--html", safe, expected=2))
        self.assertIn("directory", self.run_cli("demo", "--json", safe / "foo", expected=2))
        self.assertFalse(safe.exists())

    def test_invalid_data_is_not_scored(self):
        source = self.root / "bad.jsonl"
        source.write_text('{"id":"x"}', encoding="utf-8")
        target = self.root / "report.json"
        self.assertIn("record 1", self.run_cli("audit", source, "--json", target, expected=2))
        self.assertFalse(target.exists())

    def test_labels_are_data(self):
        row = demo_records()[0]
        row["scenarios"][0]["label"] = "</script><script>alert(1)</script>"
        row["id"] = "a&<b>"
        html = render_html(audit([row]))
        self.assertNotIn(row["scenarios"][0]["label"], html)
        self.assertNotIn(row["id"], html)
        self.assertIn(r"\u003c/script\u003e", html)
        with self.assertRaises(ValueError):
            render_html(audit([row]), lang="other")

    def test_no_future_data_in_html(self):
        html = render_html(audit(demo_records(), as_of="2026-01-01T09:00:00Z"))
        self.assertNotIn("ETA-002", html)
        self.assertIn('"alternatives":[]', html)
