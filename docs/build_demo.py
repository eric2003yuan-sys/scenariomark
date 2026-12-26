"""Regenerate the public static demo using only ScenarioMark's synthetic fixture."""

from pathlib import Path

from scenariomark import audit, demo_records, render_html

REPO = "https://github.com/eric2003yuan-sys/scenariomark"
html = render_html(audit(demo_records()), demo=True)
html = html.replace(
    "<title>ScenarioMark</title>",
    "<title>ScenarioMark · Interactive forecast audit</title>"
    '<meta name="description" content="Try a synthetic forecast audit. '
    'Change an outcome and compare Brier and ranked probability scores.">',
)
html = html.replace(
    '<main class="wrap">',
    '<main class="wrap"><nav style="margin:16px 0 -8px;display:flex;flex-wrap:wrap;gap:18px;'
    'font-size:14px;font-weight:600">'
    '<a id="pair" style="color:#087567" href="compare.html">Compare CSVs</a>'
    '<a id="study" style="color:#087567" href="case.html">Case study</a>'
    f'<a style="color:#087567" href="{REPO}">GitHub ↗</a>'
    f'<a style="color:#087567" href="{REPO}#try-the-offline-report">Install</a>'
    f'<a style="color:#087567" href="{REPO}/issues/new/choose">Feedback</a>'
    f'<a style="color:#087567" href="{REPO}/blob/main/README.zh-CN.md">中文说明</a></nav>',
)
html = html.replace('let zh = lang === "zh"', 'let zh = location.hash === "#zh"')
html = html.replace(
    "</body>",
    """<script>
function updateLinks() {
  for (const [id, file, en, cn] of [["pair","compare","Compare CSVs","核对两版 CSV"],["study","case","Case study","真实案例"]]) {
    const link = document.getElementById(id);
    link.href = file+".html"+(zh?"#zh":"");
    link.textContent = zh?cn:en;
  }
}
updateLinks();
window.addEventListener("hashchange", () => {
  zh = location.hash === "#zh";
  updateLinks();
  render();
});
</script></body>""",
)
Path(__file__).with_name("index.html").write_text(html, encoding="utf-8", newline="\n")
