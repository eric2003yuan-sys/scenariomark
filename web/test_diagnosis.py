"""Exercise the offline report using a single headless browser and fictional inputs."""

import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from scenariomark import diagnose, diagnosis_example, render_diagnosis


def check(page, result):
    get = page.locator
    for width in (320, 390, 760, 1360):
        page.set_viewport_size({"width": width, "height": 930})
        assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert get("#tiles b").all_text_contents() == ["216", "216", "0", "0"]
    assert get("#ruleList tr").count() == 5
    assert get("#channelRows tr").count() == 9
    for x in result["dimensions"]:
        get("#channelField").select_option(x["field"])
        assert get("#channelValue option").count() == len(x["groups"])
        for sub in x["groups"]:
            get("#channelValue").select_option(sub["name"])
            for w in ("unit", "row"):
                get("#channelWeight").select_option(w)
                for i, t in enumerate(sub["periods"]):
                    line = get("#channelRows tr").nth(3 * i).locator("td").all_text_contents()
                    assert line[0] == t["period"] and int(line[1]) == t["n"]
                    if t["n"]:
                        a = t["calibration"]["low"]
                        mark = a["equal_cluster"] if w == "unit" else a
                        assert abs(float(line[7]) - mark["contribution"]) < 5.00001e-6
                    else:
                        assert line[7] == "—"
    get("#channelField").select_option("")
    for i, trial in enumerate(result["rules"]):
        get("#ruleList button").nth(i).click()
        expect(get("#ruleName")).to_contain_text(trial["name"])
        assert get("#periodRows tr").count() == 3
        for field, groups in trial["by_tag"].items():
            get("#slice").select_option(field)
            assert get("#byRule tr").count() == len(groups)
        if trial["summary"]["n"]:
            get("#inspect").click()
            expect(get("#count")).to_contain_text("of " + str(trial["summary"]["n"]))
            expect(get("#detail")).to_contain_text("Before")
        else:
            expect(get("#inspect")).to_be_disabled()
            expect(get("#decision")).to_contain_text("after issue")
    for field in result["dimensions"]:
        get("#dimension").select_option(field["field"])
        assert get("#groupRows tr").count() == len(field["groups"])
    for key, n in (("Flip", 33), ("Endpoint", 15), ("Edge", 9)):
        get("#inspect" + key).click()
        expect(get("#count")).to_contain_text("of " + str(n))
        expect(get("#detail")).to_contain_text("Using the nearer edges")
    get("#verdict").select_option("common")
    expect(get("#count")).to_contain_text("of 171")
    get("#reset").click()
    get("#next").click()
    expect(get("#count")).to_contain_text("13–24")
    get("#prev").click()
    get("#period").select_option("Month 2")
    expect(get("#count")).to_contain_text("of 72")
    get("#find").fill("zzzz")
    expect(get("#count")).to_contain_text("0 records")
    assert get("#bounds button").count() == 3
    for i, x in enumerate(result["interval_checks"]):
        get("#bounds button").nth(i).click()
        expect(get("#detail")).to_contain_text(x["id"])
        expect(get("#detail")).to_contain_text("Prior ranges")
    get("#sensitivity summary").click()
    assert get("#ties tr").count() == result["order_check"]["distinct"]
    assert "NaN" not in get("body").inner_text()
    assert "undefined" not in get("body").inner_text()


def main():
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
        rows, plan = diagnosis_example()
        result = diagnose(rows, plan=plan)
        path = Path(folder) / "check.html"
        path.write_text(render_diagnosis(result), encoding="utf-8")
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_default_timeout(3000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request", lambda r: errors.append(r.url) if not r.url.startswith("file:") else None
        )
        page.goto(path.as_uri())
        check(page, result)
        rows[0]["id"] = "</script><img src=x>"
        for name, when, n in [
            ("empty", "2020-01-01T00:00:00Z", 0),
            ("wait", "2025-01-01T09:00:00Z", 1),
            ("simple", None, 1),
        ]:
            record = {
                k: v for k, v in rows[0].items() if k not in {"change", "regrade", "source_ranges"}
            }
            example = diagnose([record], as_of=when)
            path = Path(folder) / (name + ".html")
            path.write_text(render_diagnosis(example), encoding="utf-8")
            page.goto(path.as_uri())
            assert page.locator("#records button").count() == n
            if n:
                expect(page.locator("#detail")).to_contain_text("<img src=x>")
            assert page.locator("img").count() == 0
            for key in ("edges", "regrading", "rules", "intervalPanel"):
                expect(page.locator("#" + key)).to_be_hidden()
        browser.close()
        assert not errors, errors
        print("Offline diagnosis checks passed.")


if __name__ == "__main__":
    main()
