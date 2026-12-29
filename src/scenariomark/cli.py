"""Command line interface for JSON Lines audits and the reproducible demo."""

from __future__ import annotations

import argparse
import json
import sys
from importlib.resources import files
from pathlib import Path
from typing import Any

from .analysis import audit
from .comparison import compare_csv
from .demo import demo_records
from .diagnosis_demo import diagnosis_example
from .diagnosis_report import render_diagnosis
from .diagnostics import diagnose
from .records import _unique, read_jsonl
from .report import render_html
from .review import review
from .review_report import render_review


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
        sub.add_argument("--lang", choices=["en"], default="en", help=argparse.SUPPRESS)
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
    check = commands.add_parser(
        "review", help="prioritize anomalies from three-scenario JSONL records"
    )
    source = check.add_mutually_exclusive_group(required=True)
    source.add_argument("input", type=Path, nargs="?", help="UTF-8 JSON Lines file")
    source.add_argument(
        "--example",
        action="store_true",
        help="review ten synthetic deliveries included with the package",
    )
    check.add_argument("--save-input", type=Path, help="save the --example records as JSONL")
    check.add_argument("--as-of", help="cutoff with explicit UTC offset")
    check.add_argument(
        "--gap",
        type=float,
        default=0.10,
        help="largest absolute class probability gap (default 0.10)",
    )
    check.add_argument(
        "--direction-tolerance",
        type=float,
        default=0.5,
        help="minimum opposing weighted target in input units (default 0.5)",
    )
    check.add_argument(
        "--inputs-only",
        action="store_true",
        help="discard results, stored scores, checkpoints and availability flags before screening",
    )
    check.add_argument("--require-valid", action="store_true", help="exit 1 on any excluded row")
    check.add_argument("--html", type=Path, help="offline interactive review")
    check.add_argument("--json", type=Path, help="complete diagnostics")
    diag = commands.add_parser(
        "diagnose", help="trace loss by group and test correction drift offline"
    )
    incoming = diag.add_mutually_exclusive_group(required=True)
    incoming.add_argument("input", nargs="?", type=Path, help="review-compatible JSON Lines")
    incoming.add_argument(
        "--example", action="store_true", help="use the built-in synthetic history"
    )
    diag.add_argument(
        "--plan", type=Path, help="period boundaries, independent counts and simulations"
    )
    diag.add_argument("--as-of", help="UTC cutoff, including results at the instant")
    diag.add_argument("--json", type=Path, help="full machine-readable audit")
    diag.add_argument("--html", type=Path, help="interactive standalone report")
    diag.add_argument("--save-input", type=Path, help="save the example JSON Lines")
    diag.add_argument("--save-plan", type=Path, help="save the example plan")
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
        if args.command == "diagnose":
            if args.example:
                if args.plan:
                    raise ValueError("--plan is for input files, not --example")
                data, config = diagnosis_example()
                if args.as_of:
                    config.pop("expected_counts", None)
            else:
                if args.save_input or args.save_plan:
                    raise ValueError("saving input and plan requires --example")
                with args.input.open(encoding="utf-8-sig") as stream:
                    data = list(read_jsonl(stream))
                config = (
                    json.loads(
                        args.plan.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique
                    )
                    if args.plan
                    else {}
                )
                if not isinstance(config, dict):
                    raise ValueError("expected plan object")
            results = diagnose(data, plan=config, as_of=args.as_of)

            def dump(value: Any) -> str:
                return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n"

            _save(
                {
                    "json": (args.json, dump(results) if args.json else ""),
                    "html": (args.html, render_diagnosis(results) if args.html else ""),
                    "data": (
                        args.save_input,
                        "".join(json.dumps(r, allow_nan=False) + "\n" for r in data)
                        if args.save_input
                        else "",
                    ),
                    "plan": (args.save_plan, dump(config) if args.save_plan else ""),
                }
            )
            print(
                dump(
                    dict(
                        summary=results["summary"],
                        trials=[
                            {k: r[k] for k in ("name", "kind", "pattern", "action")}
                            for r in results["rules"]
                        ],
                    )
                ),
                end="",
            )
            return 0 if results["summary"]["scored"] else 1
        if args.command == "review":
            if args.save_input and not args.example:
                raise ValueError("--save-input requires --example")
            source = (
                files("scenariomark").joinpath("review_example.jsonl")
                if args.example
                else args.input
            )
            with source.open(encoding="utf-8-sig") as stream:
                result = review(
                    read_jsonl(stream),
                    as_of=args.as_of,
                    gap=args.gap,
                    direction_tolerance=args.direction_tolerance,
                    inputs_only=args.inputs_only,
                )
            _save(
                {
                    "json": (
                        args.json,
                        json.dumps(result, allow_nan=False, ensure_ascii=False, indent=2) + "\n"
                        if args.json
                        else "",
                    ),
                    "html": (args.html, render_review(result) if args.html else ""),
                    "example": (
                        args.save_input,
                        source.read_text(encoding="utf-8") if args.save_input else "",
                    ),
                }
            )
            print(json.dumps(result["summary"], ensure_ascii=False, indent=2, allow_nan=False))
            if args.require_valid and result["summary"]["excluded"]:
                return 1
            return (
                0 if result["rows"] and result["summary"]["excluded"] < len(result["rows"]) else 1
            )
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
