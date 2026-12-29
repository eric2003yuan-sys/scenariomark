"""Offline tests for the optional public Manifold resolution exporter."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

tool = Path(__file__).resolve().parents[1] / "docs/manifold_export.py"
spec = importlib.util.spec_from_file_location("manifold_export", tool)
assert spec and spec.loader
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def market(key="abc"):
    return dict(
        id=key,
        outcomeType="BINARY",
        isResolved=True,
        resolution="YES",
        createdTime=1670000000000,
        closeTime=1680000000000,
        resolutionTime=1680000001000,
    )


class Export(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name) / "input"
        self.out = Path(tmp.name) / "new.json"

    def call(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return m.main([*args, "--out", str(self.out)])

    def test_clean_without_requests(self):
        obj = {
            **market(),
            "creatorName": "Sample",
            "url": "private",
            "probability": 0.75,
            "question": "example",
        }
        self.src.write_text(json.dumps(obj))
        with patch.object(m, "fetch", side_effect=AssertionError):
            self.assertEqual(self.call("--local", str(self.src)), 0)
        self.assertEqual(json.loads(self.out.read_text()), [market()])

    def test_duplicate_key_and_duplicate_market(self):
        for text in ['{"id":"A","id":"B"}', json.dumps([market(), market()]), "[]", "[1]", "bad"]:
            self.src.write_text(text)
            self.assertEqual(self.call("--local", str(self.src)), 2)
            self.assertFalse(self.out.exists())

    def test_entire_list_checked_before_request(self):
        for text in [
            "abc",
            "market_id\nfoo\na,a",
            "market_id\nabc\nabc",
            "market_id,forecasted_at,p_yes\na,2026-12-01,.4",
            "market_id\nhttps://example.org",
            "market_id\nfoo\n../bar",
            "market_id\n",
            "market_id\n" + "\n".join(str(t) for t in range(101)),
        ]:
            self.src.write_text(text)
            with patch.object(m, "fetch") as fetch:
                self.assertEqual(self.call("--ids", str(self.src)), 2)
                fetch.assert_not_called()
            self.assertFalse(self.out.exists())

    def test_http_target_response_and_no_credentials(self):
        fake = Mock()
        resp = Mock()
        resp.status = 200
        resp.geturl.return_value = m.HOST + "abc"
        resp.read.return_value = json.dumps(market()).encode()
        fake.open.return_value = contextlib.nullcontext(resp)
        with patch.object(m.urllib.request, "build_opener", return_value=fake) as opener:
            self.assertEqual(self.call("--market", "abc"), 0)
        req = fake.open.call_args.args[0]
        self.assertIsInstance(opener.call_args.args[0], m.StayOnAPI)
        self.assertIsNone(m.StayOnAPI().redirect_request())
        self.assertEqual(req.full_url, "https://api.manifold.markets/v0/market/abc")
        self.assertEqual(req.get_method(), "GET")
        self.assertIsNone(req.data)
        self.assertFalse(any(k.lower() in ("cookie", "authorization") for k in req.headers))
        self.assertEqual(json.loads(self.out.read_text()), [market()])

    def test_nonbinary_unresolved_and_fractional(self):
        a = market()
        for extra, label in [
            ({"isResolved": False}, "unresolved"),
            ({"outcomeType": "POLL"}, "nonbinary"),
            ({"resolution": "MKT"}, "MKT"),
            ({"resolution": "CANCEL"}, "CANCEL"),
            ({"closeTime": None}, "missing_time"),
            ({"closeTime": a["createdTime"]}, "time_conflict"),
        ]:
            self.assertEqual(m.status(m.compact(dict(a, **extra))), label)

    def test_id_mismatch_and_bad_timestamps(self):
        for d in [
            dict(id="wrong"),
            dict(createdTime=True),
            dict(resolutionTime="not a time"),
            dict(closeTime=1654123456),
            dict(outcomeType=None),
            dict(isResolved="YES"),
        ]:
            with self.assertRaises(ValueError):
                m.compact(dict(market(), **d), "abc")

    def test_preserve_existing_file(self):
        self.out.write_text("keep")
        with patch.object(m, "fetch") as fetch:
            self.assertEqual(self.call("--market", "abc"), 2)
            fetch.assert_not_called()
        self.assertEqual(self.out.read_text(), "keep")

    def test_failure_does_not_export_partial_batch(self):
        self.src.write_text("market_id\nabc\ndef\n")
        with (
            patch.object(m, "fetch", side_effect=[market(), ValueError("missing")]),
            patch.object(m.time, "sleep"),
        ):
            self.assertEqual(self.call("--ids", str(self.src)), 2)
        self.assertFalse(self.out.exists())

    def test_successful_batch_keeps_order(self):
        self.src.write_text("market_id\nabc\ndef\n")
        with patch.object(m, "fetch", side_effect=market), patch.object(m.time, "sleep") as wait:
            self.assertEqual(self.call("--ids", str(self.src)), 0)
            wait.assert_called_once_with(1)
        self.assertEqual(json.loads(self.out.read_text()), [market(), market("def")])


if __name__ == "__main__":
    unittest.main()
