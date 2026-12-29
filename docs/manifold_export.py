"""Save the resolution fields for specific public Manifold IDs. Python 3.10+.

Network modes send the requested IDs to api.manifold.markets. No log of
forecasts, account, API key or order is needed. Use --local to strip a
previously saved market response without a network request.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

HOST = "https://api.manifold.markets/v0/market/"
LIMIT = 8 * 1024 * 1024
MAX_IDS = 100
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,120}")
Row = dict[str, Any]


class StayOnAPI(urllib.request.HTTPRedirectHandler):
    """Only the selected API endpoint may receive the given ID."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def unique(pairs: list[tuple[str, Any]]) -> Row:
    record: Row = {}
    for key, value in pairs:
        if key in record:
            raise ValueError("Duplicate JSON field. Check the source file.")
        record[key] = value
    return record


def read_json(raw: bytes) -> Any:
    if len(raw) > LIMIT:
        raise ValueError("JSON input exceeds 8 MiB.")
    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as e:
        raise ValueError("Expected a UTF-8 Manifold market response.") from e


def validate_id(value: Any) -> str:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError("Use a bare market ID with letters, digits, underscores or hyphens.")
    return value


def compact(original: Any, expected: str | None = None) -> Row:
    if not isinstance(original, dict):
        raise ValueError("Expected a market object.")
    key = validate_id(original.get("id"))
    if expected is not None and key != expected:
        raise ValueError("Market ID in the response differs from the requested ID.")
    kind = original.get("outcomeType")
    resolved = original.get("isResolved")
    if (
        type(resolved) is not bool
        or not isinstance(kind, str)
        or not re.fullmatch("[A-Z_0-9]+", kind)
    ):
        raise ValueError("Missing or invalid outcomeType or isResolved.")
    row: Row = dict(id=key, outcomeType=kind, isResolved=resolved)
    for field in ("createdTime", "closeTime", "resolutionTime"):
        stamp = original.get(field)
        if stamp is None:
            continue
        if type(stamp) is not int or not 10**12 <= stamp < 10**13:
            raise ValueError(f"Invalid {field}. Expected epoch milliseconds.")
        row[field] = stamp
    if resolved:
        label = original.get("resolution")
        row["resolution"] = label if label in ("YES", "NO", "CANCEL", "MKT") else "OTHER"
    return row


def status(row: Row) -> str:
    if row["outcomeType"] != "BINARY":
        return "nonbinary"
    if not row["isResolved"]:
        return "unresolved"
    if row["resolution"] not in ("YES", "NO"):
        return row["resolution"]
    if not all(k in row for k in ("createdTime", "closeTime", "resolutionTime")):
        return "missing_time"
    if min(row["closeTime"], row["resolutionTime"]) <= row["createdTime"]:
        return "time_conflict"
    return row["resolution"]


def identifiers(one: list[str] | None, file: Path | None) -> list[str]:
    if file is not None:
        if file.stat().st_size > 64 * 1024:
            raise ValueError("Expected a small text file with one ID per line.")
        lines = file.read_text(encoding="utf-8-sig").splitlines()
        if not lines or lines[0] != "market_id":
            raise ValueError("ID file must start with market_id alone. Do not pass forecast logs.")
        items = [s for s in lines[1:] if s]
    else:
        items = one or []
    if not 1 <= len(items) <= MAX_IDS:
        raise ValueError(f"Specify 1 to {MAX_IDS} public market IDs per batch.")
    # Validate the complete list before sending a single request.
    keys = [validate_id(i) for i in items]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate ID. Keep one entry per public market.")
    return keys


def fetch(key: str) -> Row:
    url = HOST + validate_id(key)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "ScenarioMark-Resolution-Export/1.0", "Accept": "application/json"},
    )
    client = urllib.request.build_opener(StayOnAPI())
    try:
        with client.open(req, timeout=20) as resp:
            if resp.status != 200 or resp.geturl() != url:
                raise ValueError("Unexpected API response.")
            return compact(read_json(resp.read(LIMIT + 1)), key)
    except urllib.error.HTTPError as e:
        raise ValueError(f"Manifold returned HTTP {e.code}. Check the ID or try later.") from e
    except (urllib.error.URLError, OSError) as e:
        raise ValueError("Could not read Manifold. Try later or use --local.") from e


def run(args: argparse.Namespace) -> list[Row]:
    if args.out.exists() or args.out.is_symlink():
        raise ValueError("Choose an unused output filename.")
    if not args.out.parent.is_dir():
        raise ValueError("Output folder does not exist.")
    if args.local is not None:
        with args.local.open("rb") as f:
            source = read_json(f.read(LIMIT + 1))
        data = source if isinstance(source, list) else [source]
        if not 1 <= len(data) <= 50000:
            raise ValueError("Use a single market or up to 50,000 saved markets.")
        rows = [compact(raw) for raw in data]
        if len({r["id"] for r in rows}) != len(rows):
            raise ValueError("Duplicate ID in the saved markets.")
    else:
        keys = identifiers(args.market, args.ids)
        print(f"Requesting {len(keys)} public ID(s) from api.manifold.markets.", file=sys.stderr)
        rows = []
        for index, key in enumerate(keys):
            if index:
                time.sleep(1)
            try:
                rows.append(fetch(key))
            except ValueError as e:
                raise ValueError(f"Request {index + 1} failed. {e} No export written.") from e
    text = json.dumps(rows, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"
    if len(text) > LIMIT:
        raise ValueError("Export would exceed 8 MiB. Use smaller batches.")
    with args.out.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--market", action="append", help="Request a public market ID, repeat for more IDs"
    )
    mode.add_argument("--ids", type=Path, help="Request IDs from a one-column market_id file")
    mode.add_argument(
        "--local", type=Path, help="Clean a saved JSON response without contacting Manifold"
    )
    parser.add_argument("--out", type=Path, required=True, help="New JSON output path")
    opts = parser.parse_args(argv)
    try:
        rows = run(opts)
    except (ValueError, OSError) as e:
        print(f"Export stopped. {e}", file=sys.stderr)
        return 2
    print(
        f"Saved {len(rows)} market(s). " + json.dumps(Counter(map(status, rows)), sort_keys=True)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
