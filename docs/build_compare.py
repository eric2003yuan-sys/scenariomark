"""Build offline comparison from explicitly named, attributed public CSVs only."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
public = []
for name in ["A", "B", "outcomes"]:
    with (ROOT / f"examples/league/{name}.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))[1:]
        if len(rows) != 380 or any(not line[0].startswith("EPL22 · ") for line in rows):
            raise ValueError("Unexpected data source")
        public.append(rows)
if not all([line[0] for line in block] == [line[0] for line in public[0]] for block in public):
    raise ValueError("The published sample should be in common event order")
payload = json.dumps(public, ensure_ascii=True, separators=(",", ":")).replace("<", r"\u003c")
page = (WEB / "compare.html.in").read_text(encoding="utf-8")
page = page.replace("/* CSS */", (WEB / "compare.css").read_text(encoding="utf-8"))
page = page.replace(
    "/* JS */",
    (WEB / "compare.js").read_text(encoding="utf-8")
    + "\n"
    + (WEB / "delimited.js").read_text(encoding="utf-8"),
)
(ROOT / "docs/compare.html").write_text(
    page.replace("<!--DATA-->", payload), encoding="utf-8", newline="\n"
)

case_json = json.loads((ROOT / "examples/coverage/study.json").read_text(encoding="utf-8"))
case_payload = json.dumps(case_json, allow_nan=False).replace("<", r"\u003c")
case = (WEB / "case.html.in").read_text(encoding="utf-8")
case = case.replace("/* CSS */", (WEB / "case.css").read_text(encoding="utf-8"))
case = case.replace("/* JS */", (WEB / "case.js").read_text(encoding="utf-8"))
(ROOT / "docs/case.html").write_text(
    case.replace("<!--DATA-->", case_payload), encoding="utf-8", newline="\n"
)
