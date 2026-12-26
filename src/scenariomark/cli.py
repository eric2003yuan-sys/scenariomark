"""Command line interface for JSON Lines audits and the reproducible demo."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .analysis import audit
from .comparison import compare_csv
from .demo import demo_records
from .records import read_jsonl
from .report import render_html


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="scenariomark", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command, help_text in [
        ("demo", "use synthetic delivery times"),
        ("audit", "read a JSONL file"),
    ]:
        sub = commands.add_parser(command, help=help_text)
        if command == "audit":
            sub.add_argument("input", type=Path, help="UTF-8 JSON Lines file")
        else:
            sub.add_argument("--save-input", type=Path, help="write synthetic input as JSONL")
        sub.add_argument(
            "--as-of", metavar="TIME", help="replay through an ISO 8601 timestamp with offset"
        )
        sub.add_argument(
            "--window", type=int, default=30, help="recent resolutions for drift (default 30)"
        )
        sub.add_argument("--bins", type=int, default=10, help="calibration bins (default 10)")
        sub.add_argument("--json", type=Path, help="save complete results")
        sub.add_argument("--html", type=Path, help="save interactive offline report")
        sub.add_argument(
            "--lang", choices=["zh", "en"], default="en", help="initial HTML language"
        )
    comp = commands.add_parser("compare", help="compare two CSV snapshots on shared events")
    for field in ("a", "b", "outcomes"):
        comp.add_argument(field, type=Path)
    comp.add_argument(
        "--check-outcomes", type=Path, help="require this second outcome file to agree"
    )
    for field in ("low", "high"):
        comp.add_argument(
            "--" + field, type=float, required=True, help="inclusive " + field + " cutoff"
        )
    comp.add_argument(
        "--allow-rounding",
        action="store_true",
        help="rescale eligible four-decimal probability triplets",
    )
    comp.add_argument("--match-date", action="store_true", help="also require equal event dates")
    comp.add_argument("--as-of", help="require timestamped inputs and compare as of this cutoff")
    comp.add_argument(
        "--require-complete", action="store_true", help="exit 1 for any excluded event or no pairs"
    )
    comp.add_argument("--json", type=Path, help="save complete audit, including source rows")
    return parser


def _save(outputs: dict[str, tuple[Path | None, str]]) -> None:
    """Check all destinations before writing. Never overwrite an existing file."""
    paths = [p.resolve() for p, _ in outputs.values() if p is not None]
    if len(set(paths)) != len(paths):
        raise ValueError("output paths must be distinct")
    for path in paths:
        if path.exists():
            raise ValueError(f"output already exists: {path}")
        if not path.parent.is_dir():
            raise ValueError(f"missing output directory: {path.parent}")
    for dest, text in outputs.values():
        if dest is not None:
            with dest.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(text)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    demo = args.command == "demo"
    try:
        if args.command == "compare":
            result = compare_csv(
                args.a,
                args.b,
                args.outcomes,
                low=args.low,
                high=args.high,
                check_outcomes=args.check_outcomes,
                allow_rounding=args.allow_rounding,
                match_date=args.match_date,
                as_of=args.as_of,
            )
            if args.json:
                _save(
                    {
                        "json": (
                            args.json,
                            json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
                            + "\n",
                        )
                    }
                )
            summary = result["summary"]
            print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
            return int(
                args.require_complete and (summary["paired"] == 0 or summary["excluded"] > 0)
            )
        options: dict[str, Any] = dict(as_of=args.as_of, bins=args.bins, window=args.window)
        outputs: dict[str, tuple[Path | None, str]] = {}
        if demo:
            records = demo_records()
            result = audit(records, **options)
            if args.save_input:
                outputs["input"] = (
                    args.save_input,
                    "".join(json.dumps(x) + "\n" for x in records),
                )
        else:
            with args.input.open(encoding="utf-8-sig") as source:
                result = audit(read_jsonl(source), **options)
        if args.html:
            outputs["html"] = (args.html, render_html(result, lang=args.lang, demo=demo))
        if args.json:
            outputs["json"] = (
                args.json,
                json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            )
        _save(outputs)
    except (ValueError, OSError) as error:
        print(f"scenariomark: {error}", file=sys.stderr)
        return 2

    if demo:
        print("Synthetic delivery-time example (hours)")
    print(json.dumps(result["summary"], ensure_ascii=False, allow_nan=False, indent=2))
    return 0
