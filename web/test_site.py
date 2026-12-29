"""Headless checks for the public entry points and local calibration tool."""

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1] / "docs"
head = "month,market,bin_low,bin_high,n,mean_predicted,observed_rate"
events = "event_id,month,market,probability,outcome"


def verify(page, base):
    s = page.locator

    def visit(dest):
        page.goto(base + dest)
        assert s('html[lang="en"]').count() == 1

    def run(value):
        if s("#load").is_hidden():
            s("#open").click()
        s("#pasteText").fill(value)
        s("#run").click()

    def fail(value, word):
        run(value)
        expect(s("#err")).to_contain_text(word)
        assert s("#results").is_hidden()
        assert not s("#count").inner_text()

    def fit():
        for w in [320, 375, 390, 600, 768, 980, 1350]:
            page.set_viewport_size(dict(width=w, height=870))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                page.url,
                w,
            )

    visit("index.html")
    fit()
    s("#inspect").click()
    expect(s("#ruleName")).to_contain_text("Transfer to on time")
    expect(s("#periodRows")).to_contain_text("+0.02810")
    fit()
    for i, label in enumerate(["ETA-07", "ETA-06", "ETA-08"], 1):
        visit("index.html")
        s(".demo button").nth(i).click()
        s("#inspect").click()
        expect(s("#details")).to_contain_text(label)
        expect(s("#count")).to_contain_text("of 1")
    visit("calibration.html#paste")
    expect(s("#pasteText")).to_be_visible()
    assert s("#count").inner_text() == "800" and s("#gap").inner_text() == "+3.25"
    fit()
    s("#fillEvents").click()
    s("#run").click()
    assert s("#count").inner_text() == "5" and s("#forecast").inner_text() == "53.80%"
    s("#range").select_option("[0.6,0.7]")
    assert s("#count").inner_text() == "1"
    s("#reset").click()
    run((root / "events.csv").read_text().replace(",", "\t"))
    assert s("#gap").inner_text() == "+6.20"
    run(head + '\n2026-01,"A, B",0.4,0.5,10,45%,50%\n2026-02,"A, B",0.4,0.5,90,45%,40%')
    assert s("#gap").inner_text() == "-4.00" and s("#series").input_value() == "A, B"
    run(events + "\nA,2026-01,Test,1,1\nB,2026-01,Test,0.9,1")
    assert s("#gap").inner_text() == "+5.00" and s("#count").inner_text() == "2"
    fail(events + "\nA,2026-01,Test,1,1\nA,2026-02,Test,0.9,1", "Repeated")
    fail(head + "\n2026-01,Test,0,0.1,1,0.01,0\n2026-01,Test,0,0.1,1,0.02,0", "Duplicate")
    fail(head + "\n2026-01,Test,0,0.2,10,.05,.1\n2026-01,Test,.1,.3,10,.2,.3", "Overlapping")
    fail(head + "\n2026-01,Test,.1,.2,1,.3,.2", "outside")
    fail(head + "\n2026-01,Test,.1,.2,0,.1,0", "blank")
    fail(head + "\n2026-13,Test,.1,.2,10,.1,0", "month")
    fail(events + "\n1,2026-01,Test,90,1", "0–1")
    fail(events + "\n1,2026-01,Test,50%,", "pending")
    fail("bad,header\nA,B", "header")
    fail("[]", "non-empty")
    fail('{"foo":"invalid"}', "calibration_buckets")
    data = [
        {
            "month": "2026-06",
            "count": 100,
            "calibration_buckets": [
                dict(bucket_lo=0.5, bucket_hi=0.6, count=100, actual_rate=0.42),
                dict(bucket_lo=0.6, bucket_hi=0.7, count=0, actual_rate=None),
            ],
        }
    ]
    run(json.dumps(data))
    assert s("#gap").inner_text() == "-18.00 to -8.00"
    expect(s("#message")).to_contain_text("Empty bands skipped")
    fit()
    fail(json.dumps(dict(data[0], count=300)), "differs")
    run(events + "\na,2026-01,<img src=x>,.5,1")
    assert not page.locator("img").count()
    s("#open").click()
    s("#clear").click()
    assert s("#results").is_hidden() and not s("#pasteText").input_value()
    s("#files").set_input_files(str(root / "calibration.csv"))
    expect(s("#origin")).to_contain_text("Local data")
    with page.expect_download() as download:
        s("#save").click()
    result = json.loads(download.value.path().read_text(encoding="utf-8"))
    assert len(result["monthly"]) == 4 and result["stats"]["n"] == 800 and "event_id" not in result
    s("#open").click()
    s("#files").set_input_files([str(root / "calibration.csv"), str(root / "events.csv")])
    expect(s("#err")).to_contain_text("one input format")
    s("#reset").click()
    expect(s("#origin")).to_contain_text("Synthetic")
    visit("compare.html#paste")
    assert s("#sheet").is_visible()
    for dest in ("demo.html", "case.html", "review.html"):
        visit(dest)
        fit()


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        page = b.new_page()
        page.set_default_timeout(4000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
        verify(page, root.as_uri() + "/")
        b.close()
        assert not errors, errors
    print("Site links, calibration, local file checks, exports, narrow and wide layouts passed.")


if __name__ == "__main__":
    main()
