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
    s('.forward-call a[href="forward.html"]').click()
    expect(s("#lines")).to_contain_text("+6.44")
    assert not any(x in s("body").inner_text() for x in ["undefined", "NaN", "Infinity"])
    print(
        "Verified navigation, thresholds, monthly replay, new periods, guardrails and offline copy."
    )


def verify_totals(page, base, directory):
    s = page.locator

    def load_sample(name):
        s("#files").set_input_files(str(data / name))
        expect(s("#status")).to_contain_text("Local calculation.")
        expect(s("#countChip")).to_have_text("Unchecked")

    def export(button):
        with page.expect_download() as download:
            s(button).click()
        out = directory / "summary.json"
        download.value.save_as(out)
        return json.loads(out.read_text(encoding="utf-8"))

    page.goto(base + "calibration.html")
    s('.forward-call a[href="forward.html#counts"]').click()
    expect(s("#countChip")).to_have_text("On hold")
    expect(s("#controlGrid")).to_contain_text("3,000 missing")
    assert s("#export").is_hidden() and not s("#fresh tr").count()
    log = export("#saveCounts")
    assert (
        "months" not in log
        and "mean" not in json.dumps(log)
        and log["coverage"]["rows"][0]["difference"] == -3000
    )
    s("#restoreBand").click()
    expect(s("#countChip")).to_have_text("Counts match")
    expect(s("#fresh")).to_contain_text("Worse")
    assert export("#export")["coverage"]["rows"][0]["actual"] == 5000
    load_sample("missing-band.csv")
    s("#countsFile").set_input_files(str(data / "independent-counts.csv"))
    expect(s("#controlGrid")).to_contain_text("3,000 missing")
    assert not s("#export").is_visible() and not s("#scoreOutput").is_visible()
    load_sample("complete-month.csv")
    n = s("#total-2027-01")
    assert n.input_value() == ""
    n.fill("2000")
    expect(s("#controlGrid")).to_contain_text("3,000 extra")
    assert not s("#fresh tr").count()
    for wrong in ["-1", "0", "1.5", "5,000", "5000e0"]:
        n.fill(wrong)
        expect(s("#controlGrid")).to_contain_text("Invalid total")
        assert not s("#export").is_visible() and not s("#saveCounts").is_visible()
    n.fill("5000")
    expect(s("#countChip")).to_have_text("Counts match")
    assert s("#fresh tr").count() == 1
    n.fill("")
    expect(s("#controlGrid")).to_contain_text("Source total needed")
    assert not s("#export").is_visible()
    s("#clearCounts").click()
    expect(s("#countChip")).to_have_text("Unchecked")
    assert export("#export")["coverage"]["status"] == "unchecked"
    load_sample("synthetic.csv")
    s("#total-2027-01").fill("3000")
    expect(s("#controlGrid")).to_contain_text("Source total needed")
    assert s("#fresh tr").count() == 1 and "2027-02" not in s("#fresh").inner_text()
    s("#total-2027-02").fill("3000")
    assert s("#fresh tr").count() == 2
    with page.expect_download() as tmp:
        s("#countsTemplate").click()
    assert tmp.value.path().read_text() == "month,expected_n\n2027-01,\n2027-02,\n"
    s("#pasteTotals summary").click()
    box = s("#totalsText")
    box.fill("month,expected_n\n2027-01,3000\n2027-01,3100")
    assert s("#fresh tr").count() == 0 and s("#export").is_hidden()
    s("#applyTotals").click()
    expect(s("#countStatus")).to_contain_text("Duplicate")
    box.fill("month\texpected_n\n2027-03\t25\n2027-01\t3000\n2027-02\t3400")
    s("#applyTotals").click()
    expect(s("#controlGrid")).to_contain_text("Missing month")
    expect(s("#controlGrid")).to_contain_text("400 missing")
    assert s("#fresh tr").count() == 1
    partial = export("#saveCounts")
    assert partial["coverage"]["held"] == ["2027-02", "2027-03"]
    assert not any(
        v in json.dumps(partial)
        for v in ["mean_saved", "lower loss", "higher loss", "wide", "review", "observed"]
    )
    box.fill("month,expected_n\n2027-02,3000\n2027-01,3000\n2026-10,16365")
    s("#applyTotals").click()
    good = export("#export")
    assert good["coverage"]["status"] == "matched" and good["coverage"]["excluded"] == ["2026-10"]
    assert good["evidence"] == "unverified"
    assert good["months"][0]["wide"]["verdict"] == "lower loss"
    assert good["months"][1]["wide"]["verdict"] == "higher loss"
    for width in (320, 375, 768, 1300):
        page.set_viewport_size(dict(width=width, height=860))
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    s("#reset").click()
    assert s("#new").is_hidden() and not s("#controlGrid input").count()
    print(
        "Verified independent totals, missing/extra matches, missing months, stale edits, offline exports and reset."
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
        verify_totals(page, site, Path(dirname))
        b.close()
        assert not errors, errors


if __name__ == "__main__":
    main()
