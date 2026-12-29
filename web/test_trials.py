"""Drive the two standalone browser tools and check all 380 match scores with Python."""

from __future__ import annotations

import csv
import json
from math import isclose
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from scenariomark import Scenario, score

site = Path(__file__).resolve().parents[1] / "docs"


def verify(page, base):
    item = page.locator

    def fit():
        for width in [320, 390, 768, 900, 1100, 1360]:
            page.set_viewport_size({"width": width, "height": 850})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                page.url,
                width,
            )

    def export():
        with page.expect_download() as info:
            item("#save").click()
        return json.loads(info.value.path().read_text())

    page.goto(base + "markets.html")
    fit()
    assert item("#score b").all_text_contents() == ["4", "0.25688", "-0.10667", "5"]
    item("#view").select_option("skipped")
    expect(item("#showing")).to_contain_text("of 5")
    expect(item("#rowList")).to_contain_text("Fractional")
    item("#find").fill("bridge")
    expect(item("#showing")).to_contain_text("of 1")
    item("#lead").select_option("24")
    assert export()["summary"]["paired"] == 1
    item("#lead").select_option("168")
    assert export()["summary"]["saved"] is None
    item("#open").click()
    fit()
    assert not item("#csv").input_value() and not item("#json").input_value()
    for key, path in [("csv", "market-log.csv"), ("json", "market-example.json")]:
        item("#" + key + "File").set_input_files(str(site / path))
        expect(item("#" + key)).not_to_have_value("")
    item("#run").click()
    assert export()["eligible"] == 7
    item("#json").fill("[]")
    assert item("#results").is_hidden() and item("#save").is_disabled()
    item("#run").click()
    expect(item("#error")).to_contain_text("market")
    item("#guide").click()
    log = item("#csv").input_value().splitlines()
    assert len(log) == 4 and not item("#json").input_value()
    test = dict(
        id=log[1].split(",")[0],
        createdTime=1644103005345,
        closeTime=1667894340000,
        resolutionTime=1667914998256,
        isResolved=True,
        resolution="NO",
        outcomeType="BINARY",
    )
    item("#json").fill(json.dumps(test))
    item("#run").click()
    result = export()
    assert result["origin"] == "Fictional forecast log"
    assert result["eligible"] == 2 and len(result["excluded"]) == 1
    assert result["summary"]["n"] == 1 and isclose(result["summary"]["saved"], 0.36)
    item("#csv").fill(log[0] + "\n" + log[3])
    item("#run").click()
    assert export()["summary"]["n"] == 0
    expect(item("#rowList")).to_contain_text("At or after cutoff")
    item("#clear").click()
    assert item("#results").is_hidden()
    item("#fill").click()
    fit()
    assert export()["summary"]["n"] == 4

    page.goto(base + "football.html")
    fit()
    result = export()
    assert result["summary"]["scaled"] == 74
    with (site / "football.csv").open(encoding="utf-8") as f:
        for row, actual in zip(csv.DictReader(f), result["items"], strict=True):
            p = [float(row["p_" + k]) for k in ("away", "draw", "home")]
            y = {"2": -1, "X": 0, "1": 1}[row["result"]]
            s = score(
                [
                    Scenario(k, v / sum(p), i - 1)
                    for i, (v, k) in enumerate(zip(p, "2X1", strict=True))
                ],
                y,
            )
            assert row["event_id"] == actual["id"]
            assert isclose(s.brier, actual["loss"], abs_tol=1e-12)
            assert isclose(s.rps, actual["rps"], abs_tol=1e-12)
            assert isclose(sum(actual["parts"]), s.brier, abs_tol=1e-12)
    item("#view").select_option("hurt")
    expect(item("#showing")).to_contain_text("of 217")
    item("#next").click()
    expect(item("#showing")).to_contain_text("11–20")
    item("#prev").click()
    item("#view").select_option("round")
    expect(item("#showing")).to_contain_text("of 74")
    item("#open").click()
    fit()
    assert not item("#round").is_checked()
    item("#csvFile").set_input_files(str(site / "football.csv"))
    expect(item("#csv")).not_to_have_value("")
    item("#run").click()
    assert item("#results").is_hidden()
    expect(item("#error")).to_contain_text("0.0001")
    item("#round").check()
    item("#run").click()
    assert export()["summary"] == result["summary"]
    item("#round").uncheck()
    assert item("#results").is_hidden()
    header = "event_id,event_date,p_away,p_draw,p_home,result"
    item("#csv").fill(header + "\n<img src=evil>,2025-02-28,.2,.3,.5,1")
    item("#run").click()
    assert not item("img").count()
    assert item("#rowList button").inner_text() == "<img src=evil>"
    item("#csv").fill(header + "\na,2025-01-01,.2,.4,.3,1")
    assert item("#results").is_hidden()
    item("#run").click()
    assert not item("#rowList").text_content() and item("#save").is_disabled()
    item("#clear").click()
    assert item("#csv").input_value() == ""
    source = "fixture_id,kickoff_utc,league,league_slug,country,home_team,away_team,home_score,away_score,result,p_home,p_draw,p_away,lambda_home,lambda_away,pick,pick_correct,model_version,match_url"
    item("#csv").fill(
        source
        + "\n1,2025-01-02T00:00:00Z,North,n,Test,H,A,2,0,1,.5,.3,.2,0,0,1,true,v1,ref\n2,2025-01-03T00:00:00Z,South,s,Test,C,D,1,1,X,.5,.3,.2,0,0,1,false,v1,ref"
    )
    item("#run").click()
    for group, count in [("league", 2), ("month", 1), ("league", 2)]:
        item("#group").select_option(group)
        assert item("#timeRows tr").count() == count
    item("#demo").click()
    assert item("#score b").first.inner_text() == "380"
    assert "NaN" not in item("body").inner_text()
    page.goto(base + "markets.html#paste")
    assert item("#paste").is_visible() and item("#results").is_hidden()
    page.goto(base + "football.html#paste")
    assert not item("#csv").input_value() and item("#paste").is_visible()


if __name__ == "__main__":
    errors = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        page = b.new_page()
        page.set_default_timeout(3500)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
        verify(page, site.as_uri() + "/")
        b.close()
    assert not errors, errors
    print("Two local import workflows and all 380 Brier and RPS values verified.")
