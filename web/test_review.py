"""Headless smoke test for the independent, offline review report."""

import json
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from scenariomark import read_jsonl, render_review, review

root = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
        fixture = (root / "examples/review.jsonl").read_text(encoding="utf-8")
        records = list(read_jsonl(fixture.splitlines()))
        path = Path(folder) / "trial.html"
        path.write_text(render_review(review(records)), encoding="utf-8")
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_default_timeout(4000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "request",
            lambda request: errors.append(request.url) if request.url.startswith("http") else None,
        )
        page.goto(path.as_uri())
        get = page.locator
        for width in (320, 390, 720, 1200):
            page.set_viewport_size({"width": width, "height": 880})
            assert page.evaluate("document.documentElement.scrollWidth") <= width
        expect(get("#tiles")).to_contain_text("Scored5")
        assert get("#priorities button").count() == 3
        get("#priorities button").first.click()
        expect(get("#details")).to_contain_text("ETA-06")
        assert get("#noteReason").input_value() == "scale_candidate"
        get("#decision").select_option("confirmed")
        get("#note").fill("<img> | verify units")
        get("#filter").select_option("midpoint_sum")
        expect(get("#details")).to_contain_text("103.0%")
        expect(get("#details")).to_contain_text("Feasible example")
        get("#decision").select_option("insufficient")
        with page.expect_download() as artifact:
            get("#saveNotes").click()
        target = Path(folder) / "notes.json"
        artifact.value.save_as(target)
        doc = json.loads(target.read_text(encoding="utf-8"))
        assert len(doc["entries"]) == 2 and "scenarios" not in target.read_text(encoding="utf-8")
        page.reload()
        assert get("#saveNotes").is_disabled()
        get("#notesFile").set_input_files(target)
        expect(get("#noteMessage")).to_contain_text("imported")
        get("#filter").select_option("scale_candidate")
        assert get("#decision").input_value() == "confirmed"
        assert get("#note").input_value() == "<img> | verify units"
        get("#note").fill("New note")
        get("#notesFile").set_input_files(target)
        expect(get("#noteMessage")).to_contain_text("failed")
        assert get("#note").input_value() == "New note"
        get("#all").click()
        get("#search").fill("order-3")
        expect(get("#count")).to_contain_text("of 2")
        get("#events button").last.click()
        expect(get("#details")).to_contain_text("Current minus earlier loss")
        get("#search").fill("")
        get("#outcome").click()
        get("#filter").select_option("range_miss")
        expect(get("#details")).to_contain_text("Ranges containing the outcome: C")
        assert page.locator("img").count() == 0
        records[0]["id"] = "</script><img onerror=bad>"
        records[0]["group"] = "__proto__"
        records[1]["id"] = "REPORT_DIGEST"
        path.write_text(render_review(review(records)), encoding="utf-8")
        page.reload()
        get("#group").select_option("__proto__")
        get("#all").click()
        expect(get("#details")).to_contain_text(records[0]["id"])
        assert page.locator("img").count() == 0
        get("#notesFile").set_input_files(target)
        expect(get("#noteMessage")).to_contain_text("failed")
        assert get("#saveNotes").is_disabled()
        path.write_text(
            render_review(review(records, as_of="2000-01-01T00:00:00Z")), encoding="utf-8"
        )
        page.reload()
        expect(get("#count")).to_contain_text("0 records")
        assert get("#comparison").is_hidden()
        path.write_text(render_review(review(records, inputs_only=True)), encoding="utf-8")
        page.reload()
        assert get("#outcome").is_hidden()
        expect(get("#about")).to_contain_text("Input-only review")
        assert get("#calibration").is_hidden()
        assert not errors, errors
        browser.close()
    print("Offline report, injection safety, event history and decisions passed.")


if __name__ == "__main__":
    main()
