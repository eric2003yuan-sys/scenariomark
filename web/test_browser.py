"""Optional headless checks. Run with Playwright and an installed copy of ScenarioMark."""

import json
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

from scenariomark import compare_csv

root = Path(__file__).resolve().parents[1]
examples = root / "examples" / "league"
files = [examples / (name + ".csv") for name in ("A", "B", "outcomes")]


def verify(page, folder):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda request: errors.append(request.url) if request.url.startswith("http") else None,
    )
    page.set_default_timeout(4000)
    page.goto((root / "docs/compare.html").as_uri())
    s = page.locator
    for w in (320, 390, 785, 1000, 1450):
        page.set_viewport_size({"width": w, "height": 825})
        s('html[lang="en"]').wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w

    def export():
        with page.expect_download() as json_download:
            s("#export").click()
        json_download.value.save_as(folder / "results.json")
        return json.loads((folder / "results.json").read_text(encoding="utf-8"))["rows"]

    def load(paths):
        if not s("#files").is_visible():
            s("#open").click()
        for name, path in zip(("fa", "fb", "fo", "fc"), paths, strict=False):
            s("#" + name).set_input_files(path)
        s("#go").click()
        s("#files").wait_for(state="hidden")

    assert "380 / 380" in s("#kpis").inner_text()
    s("#sheetBtn").click()
    s("#exampleSheet").click()
    example = s("#sheetText").input_value()
    template = (root / "docs/template.csv").read_text().strip()
    assert example.replace("\t", ",") == template
    for k, table in enumerate((example, template)):
        if not s("#sheet").is_visible():
            s("#sheetBtn").click()
        s("#sheetText").fill(table)
        s("#runSheet").click()
        assert "2 / 4" in s("#kpis").inner_text()
        if k:  # Exercise the second delimiter without repeating the same download.
            continue
        events = {r["id"]: r for r in export()}
        assert events["order-01"]["a"]["raw"][0] == "60%"
        assert abs(events["order-01"]["A"]["rps"] - 0.085) < 1e-12
        assert not events["order-04"]["paired"]
        assert not events["order-03"]["paired"]
    s("#sheetBtn").click()
    s("#sheetText").fill(example + "\n" + example.splitlines()[1])
    s("#runSheet").click()
    assert "Repeated ID" in s("#sheetError").inner_text()
    s("#restore").click()
    assert not s("#sheetText").input_value()
    assert "380 / 380" in s("#kpis").inner_text()
    load(files)
    assert "227 / 380" in s("#kpis").inner_text()
    for strict, by_date in [(True, False), (False, False), (False, True), (True, True)]:
        s("#strict" if strict else "#tolerant").click()
        s("#date" if by_date else "#key").click()
        rows = export()
        result = compare_csv(*files, low=-1, high=1, match_date=by_date, allow_rounding=not strict)
        ref = {x["event_id"]: x for x in result["events"]}
        assert len(rows) == len(ref)
        for row in rows:
            event = ref[row["id"]]
            assert row["paired"] == event["included"]
            if row["paired"]:
                for role in ("a", "b"):
                    for metric in ("rps", "brier"):
                        assert abs(row[role.upper()][metric] - event[role][metric]) < 1e-12

    s("#restore").click()
    s("#filter").select_option("flip")
    assert "57" in s("#count").inner_text()
    s("#next").click()
    s("#prev").click()
    s("#search").fill("no_such_id")
    assert "No matching rows" in s("#count").inner_text()
    s("#restore").click()
    s("#open").click()
    local = []
    for i in range(3):
        target = folder / f"template-{i}.csv"
        with page.expect_download() as dl:
            s("#templates button").nth(i).click()
        dl.value.save_as(target)
        local.append(target)
    load(local)
    assert "2 / 3" in s("#kpis").inner_text()
    check = folder / "check.csv"
    check.write_text(
        local[-1].read_text(encoding="utf-8-sig").replace("2026-01-09,0", "2026-01-09,2"),
        encoding="utf-8",
    )
    load([*local, check])
    assert "1 / 3" in s("#kpis").inner_text()
    assert sum(bool(r.get("conflict")) for r in export()) == 1
    s("#restore").click()
    for name in local:
        text = name.read_text(encoding="utf-8-sig").replace("order-01", '"<img src=x>,1"')
        if name == local[0]:
            text += "\n" + text.splitlines()[2]
        name.write_text(text, encoding="utf-8")
    load(local)
    assert "1 / 3" in s("#kpis").inner_text()
    assert not s("img").count()
    assert any("duplicate lines" in str(r["tags"]) for r in export())
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        verify(browser.new_page(), Path(temp))
        browser.close()
        print(
            "Browser and Python agree across four policies. File handling and language checks passed."
        )
