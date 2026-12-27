const $ = (id) => document.getElementById(id);
const sample = JSON.parse($("sample").textContent);
const countFormat = new Intl.NumberFormat("en-US");
const rateFormat = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  useGrouping: false,
});
const numberValue = (x) => rateFormat.format(Math.round(x * 1e12) / 1e10);
const pct = (x) => numberValue(x) + "%";
const delta = (x) =>
  (x > 0.00005 ? "+" : "") + numberValue(Math.abs(x) < 0.00005 ? 0 : x);
const gapText = (low, high) =>
  Math.abs(low - high) < 1e-12 ? delta(low) : delta(low) + " to " + delta(high);
const edge = (x) => Number((100 * x).toFixed(10)) + "%";
const bandKey = (x) => JSON.stringify([x.lo, x.hi]);
const bandLabel = (x) => edge(x.lo) + "–" + edge(x.hi);
function put(id, value) {
  $(id).textContent = value;
}
function cell(row, value, style = "") {
  const td = document.createElement("td");
  td.append(value);
  td.className = style;
  row.append(td);
}
function plot(x) {
  const bar = document.createElement("div");
  bar.className = "rail";
  bar.setAttribute("aria-hidden", "true");
  const mark = (name, left, width) => {
    const i = document.createElement("i");
    i.className = name;
    i.style.left = left * 100 + "%";
    if (width != null) i.style.width = width * 100 + "%";
    bar.append(i);
  };
  mark("band", x.lo, x.hi - x.lo);
  if (x.predicted !== null) mark("mark", x.predicted);
  mark("bubble", x.observed);
  return bar;
}
let batch = null,
  summary = null,
  isDemo = true,
  loadId = 0;
function render() {
  const market = $("series").value,
    band = $("range").value;
  const all = batch.data.filter((x) => x.market === market);
  const rows = all.filter((x) => bandKey(x) === band);
  const stats = groupBands(rows),
    hasBounds = stats.mean === null;
  const { n, mean, rate, gapLow, gapHigh } = stats;
  const [lo, hi] = JSON.parse(band);
  const missingCount = rows.filter((row) => row.predicted === null).length;
  put("origin", isDemo ? "Synthetic example" : "Local data");
  put("count", countFormat.format(n));
  put("forecast", hasBounds ? bandLabel(rows[0]) : pct(mean));
  put("actual", pct(rate));
  put("gap", gapText(gapLow, gapHigh));
  $("gap").classList.toggle("range", hasBounds);
  $("forecast").classList.toggle("range", hasBounds);
  const above = rows.filter(
    (x) => x.observed > (x.predicted ?? x.hi) + 1e-12,
  ).length;
  const below = rows.filter(
    (x) => x.observed < (x.predicted ?? x.lo) - 1e-12,
  ).length;
  const months = new Set(all.map((x) => x.month)).size;
  const phrase =
    gapLow > 1e-12 ? "above" : gapHigh < -1e-12 ? "below" : "within";
  const gapTitle = hasBounds
    ? "Observed frequency is " +
      phrase +
      " the possible range of mean forecasts."
    : "Observed frequency is " +
      (phrase === "within" ? "in line with" : phrase) +
      " the mean forecast.";
  put("headline", gapTitle);
  put(
    "caption",
    bandLabel(rows[0]) +
      " · " +
      rows.length +
      " of " +
      months +
      " reported months represented. " +
      above +
      " above, " +
      below +
      " below, " +
      (rows.length - above - below) +
      " tied or inside the range. Larger samples carry more weight.",
  );
  const body = $("rows");
  body.replaceChildren();
  for (const item of rows) {
    const tr = document.createElement("tr"),
      one = groupBands([item]);
    cell(tr, item.month);
    cell(tr, countFormat.format(item.n));
    cell(tr, plot(item), "plot");
    cell(tr, item.predicted === null ? "Unknown" : pct(item.predicted));
    cell(tr, pct(item.observed));
    cell(tr, gapText(one.gapLow, one.gapHigh), "gap");
    body.append(tr);
  }
  const note = hasBounds
    ? "The mean is missing in " +
      missingCount +
      " of " +
      rows.length +
      " rows. The predicted card shows the band. The gap uses bounds, without assuming the midpoint."
    : "A positive gap means the event happened more often than forecast. Compare this same band on fresh outcomes before changing forecasts.";
  put(
    "message",
    note +
      (n < 100 ? " Small sample. Interpret cautiously." : "") +
      (batch.empty
        ? " Empty bands skipped across this input: " + batch.empty + "."
        : ""),
  );
  put(
    "provenance",
    "Export includes the series, selected monthly totals and rates. Keep it private.",
  );
  summary = {
    schema: "scenariomark.calibration.v1",
    source: isDemo ? "synthetic" : "local",
    format: batch.format,
    market,
    band: [lo, hi],
    gap_definition: "observed minus predicted, in probability units",
    stats,
    monthly: rows,
  };
}
function chooseRange(preferred) {
  const keys = new Map();
  for (const r of batch.data)
    if (r.market === $("series").value) keys.set(bandKey(r), r);
  $("range").replaceChildren();
  for (const [key, row] of [...keys].sort(
    (a, b) => a[1].lo - b[1].lo || a[1].hi - b[1].hi,
  ))
    $("range").add(new Option(bandLabel(row), key));
  if (keys.has(preferred)) $("range").value = preferred;
  else if (keys.has("[0.5,0.6]")) $("range").value = "[0.5,0.6]";
  render();
}
function showInput(open) {
  $("load").hidden = !open;
  $("open").setAttribute("aria-expanded", String(open));
  if (open) $("pasteText").focus({ preventScroll: true });
}
function clear() {
  loadId++;
  batch = summary = null;
  $("files").value = $("pasteText").value = "";
  $("err").hidden = true;
  $("results").hidden = true;
  put("err", "");
  for (const id of [
    "series",
    "range",
    "rows",
    "count",
    "forecast",
    "actual",
    "gap",
    "headline",
    "caption",
    "message",
    "origin",
    "provenance",
  ])
    $(id).replaceChildren();
}
function error(e) {
  const original = $("pasteText").value;
  clear();
  $("pasteText").value = original;
  showInput(true);
  put("err", e.message);
  $("err").hidden = false;
}
function use(sources, demo = false) {
  try {
    if (sources.reduce((n, s) => n + s.length, 0) > 12000000)
      throw Error("Please use a smaller sample (12 MB or less).");
    const previous = demo ? null : $("series").value,
      priorRange = demo ? null : $("range").value;
    const result = summarizeBands(sources);
    clear();
    isDemo = demo;
    batch = result;
    const bySeries = new Set(batch.data.map((x) => x.market));
    for (const key of bySeries) $("series").add(new Option(key, key));
    if (bySeries.has(previous)) $("series").value = previous;
    chooseRange(priorRange);
    showInput(false);
    $("results").hidden = false;
    if (!demo) $("results").scrollIntoView({ block: "nearest" });
  } catch (e) {
    error(e);
  }
}
$("open").onclick = () => {
  showInput(true);
  $("load").scrollIntoView({ block: "nearest" });
};
$("close").onclick = () => {
  showInput(false);
  $("open").focus({ preventScroll: true });
};
$("clear").onclick = () => {
  clear();
  showInput(true);
};
$("reset").onclick = () => {
  clear();
  use([sample.monthly], true);
};
$("run").onclick = () => {
  loadId++;
  use([$("pasteText").value]);
};
$("fillBins").onclick = () => {
  $("pasteText").value = sample.monthly;
  $("err").hidden = true;
};
$("fillEvents").onclick = () => {
  $("pasteText").value = sample.events;
  $("err").hidden = true;
};
$("useFiles").onclick = () => $("files").click();
$("files").onchange = async () => {
  const files = Array.from($("files").files);
  if (!files.length) return;
  const id = ++loadId;
  try {
    if (files.reduce((n, f) => n + f.size, 0) > 12000000)
      throw Error("Please use a smaller sample (12 MB or less).");
    const inputs = await Promise.all(files.map((f) => f.text()));
    if (loadId === id) use(inputs);
  } catch (e) {
    if (loadId === id) error(e);
  }
};
$("series").onchange = () => chooseRange($("range").value);
$("range").onchange = render;
$("save").onclick = () => {
  if (!summary) return;
  const blob = new Blob([JSON.stringify(summary, null, 2) + "\n"], {
    type: "application/json",
  });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "calibration-summary.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
use([sample.monthly], true);
if (location.hash === "#paste") showInput(true);
