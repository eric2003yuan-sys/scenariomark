"""Exercise the local replay page and navigation using synthetic or public aggregates only."""

import json
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
site = (root / "docs").as_uri() + "/"
data = root / "examples" / "home-win"


def verify(page, base, directory):
    s = page.locator

    def fit():
        for width in [320, 390, 768, 1100, 1400]:
            page.set_viewport_size(dict(width=width, height=910))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                width,
                page.url,
            )

    page.goto(base + "index.html")
    fit()
    s("a[href='forward.html']").first.click()
    expect(s("h1")).to_contain_text("home-win correction")
    fit()
    assert s("html").get_attribute("lang") == "en"
    expect(s("#result")).to_contain_text("1,248")
    expect(s("#scores")).to_contain_text("−0.00120")
    s("#views [data-id='all']").click()
    expect(s("#scores")).to_contain_text("0.00096")
    s("#showNov").click()
    expect(s("#exposure")).to_contain_text("3,590 of 7,413 matches (48.4%)")
    assert s("#dist td.bad").count() == 4
    for month in ("sep", "oct", "nov", "later", "all"):
        s("#period").select_option(month)
        assert s("#dist tr").count() in (10, 11)
    # Landing from another section can reuse the same document.
    page.goto(base + "forward.html#november")
    expect(s("#exposure")).to_contain_text("3,590 of 7,413 matches (48.4%)")
    assert s("#period").input_value() == "nov"
    page.goto(base + "forward.html#next")
    s("#shift").select_option("3.13")
    expect(s("#result")).to_contain_text("1,212")
    s("#nov").click()
    expect(s("#result")).to_contain_text("616")
    s("#wins").fill("2200")
    expect(s("#result")).to_contain_text("whole number")
    s("#blank").click()
    s("#published").click()
    expect(s("#status")).to_contain_text("Historical replay")
    assert s("#fresh tr").count() == 2
    expect(s("#fresh tr").first).to_contain_text("16,365")
    published = s("#fresh").inner_text()
    s("#reset").click()
    s("#files").set_input_files(str(data / "monthly.csv"))
    expect(s("#status")).to_contain_text("Local calculation")
    assert s("#fresh").inner_text() == published
    s("#demo").click()
    expect(s("#call")).to_contain_text("increase loss")
    expect(s("#call")).to_contain_text("1.565 pp")
    fit()
    s("#next details summary").first.click()
    original = (data / "monthly.csv").read_text(encoding="utf-8")
    example = (data / "synthetic.csv").read_text(encoding="utf-8")
    s("#raw").fill(original + example.split("\n", 1)[1])
    s("#run").click()
    assert s("#fresh tr").count() == 2 and "2026-" not in s("#fresh").inner_text()
    with page.expect_download() as item:
        s("#export").click()
    export = directory / "check.json"
    item.value.save_as(export)
    result = json.loads(export.read_text(encoding="utf-8"))
    assert result["origin"] == "local" and result["mode"] == "later"
    assert result["months"][1]["wide"]["verdict"] == "higher loss"
    assert len(result["omittedHistory"]) == 3 and "replay" not in result
    s("#raw").fill(example + example.splitlines()[1])
    s("#run").click()
    expect(s("#status")).to_contain_text("Duplicate")
    assert s("#new").is_hidden() and s("#fresh tr").count() == 0
    s("#reset").click()
    assert not s("#raw").input_value()
    if base.startswith("file:"):
        assert s("#offline").is_hidden()
    else:
        with page.expect_download() as item:
            s("#offline").click()
        copy = directory / "offline.html"
        item.value.save_as(copy)
        assert copy.read_bytes() == (root / "docs/forward.html").read_bytes()
        page.goto(copy.resolve().as_uri())
        assert s("#offline").is_hidden()
        s("#published").click()
        assert s("#fresh").inner_text() == published
    page.goto(base + "calibration.html")
    fit()
    s(".forward-call a").click()
    expect(s("#lines")).to_contain_text("+6.44")
    assert not any(x in s("body").inner_text() for x in ["undefined", "NaN", "Infinity"])
    print(
        "Verified navigation, thresholds, monthly replay, new periods, guardrails and offline copy."
    )


def main():
    with tempfile.TemporaryDirectory() as dirname, sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        page = b.new_page()
        page.set_default_timeout(4500)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
        verify(page, site, Path(dirname))
        b.close()
        assert not errors, errors


if __name__ == "__main__":
    main()
