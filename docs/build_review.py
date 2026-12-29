"""Generate the public example from the fixed synthetic fixture, including example links."""

from pathlib import Path

from scenariomark import read_jsonl, render_review, review

root = Path(__file__).resolve().parents[1]
with (root / "examples/review.jsonl").open(encoding="utf-8") as stream:
    result = review(read_jsonl(stream))
if [r["id"] for r in result["rows"]] != [f"ETA-{i:02}" for i in range(1, 11)]:
    raise ValueError("expected the synthetic delivery example")
page = render_review(result)
page = page.replace(
    "<title>ScenarioMark · Review</title>",
    """<title>ScenarioMark · Try a forecast review</title>
<meta name="description" content="Inspect ten synthetic deliveries for unit errors, non-unit probability totals and disputed settlements in an interactive review.">
<meta property="og:title" content="ScenarioMark · Review a forecast">
<meta property="og:image" content="https://eric2003yuan-sys.github.io/scenariomark/preview.png">""",
)
page = page.replace(
    "<main>",
    """<main>
    <nav style="font-size:14px;margin-bottom:16px">
    <a style="color:#087567" href="index.html">Home</a>
    <a style="color:#087567" href="diagnosis.html">Diagnose changes</a>
    <a style="color:#087567" href="calibration.html">Calibration</a>
    <a style="color:#087567" href="compare.html">Compare</a>
    <a style="color:#087567" href="https://github.com/eric2003yuan-sys/scenariomark/blob/main/docs/review.md">Use your own data</a>
    <a style="color:#087567" href="https://github.com/eric2003yuan-sys/scenariomark/issues/new?template=feedback.md">Feedback</a>
    </nav><p>Synthetic delivery times in hours · Choose a reason to inspect a record. To try this locally, run <code style="overflow-wrap:anywhere">scenariomark review --example --html review.html</code>.</p>""",
)
page = page.replace(
    "</body>",
    """<script>
function selectExample(){
 const flag = location.hash.slice(1);
 if(!["range_miss","scale_candidate","midpoint_sum"].includes(flag))return;
 document.getElementById(flag==="range_miss"?"outcome":"input").click();
 const filter=document.getElementById("filter");
 filter.value=flag;
 filter.dispatchEvent(new Event("change"));
 document.getElementById("records").scrollIntoView();
}
selectExample();
window.addEventListener("hashchange",selectExample);
</script></body>""",
)
(root / "docs/review.html").write_text(page, encoding="utf-8", newline="\n")
