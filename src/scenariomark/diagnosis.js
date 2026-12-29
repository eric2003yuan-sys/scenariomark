const $ = (id) => document.getElementById(id),
  d = JSON.parse($("data").textContent),
  s = d.summary;
const text = (id, x) => {
  $(id).textContent = x;
};
const el = (tag, x = "", cl = "") => {
  const e = document.createElement(tag);
  e.textContent = x;
  e.className = cl;
  return e;
};
const fmt = (x, n = 5) => (x == null ? "—" : x.toFixed(n)),
  pct = (x) => (x == null ? "—" : (100 * x).toFixed(1) + "%"),
  words = (x) => x.replaceAll("_", " ");
function signed(x, good = true) {
  if (x == null) return "—";
  const v = Math.abs(x) < 1e-12 ? 0 : x;
  return el(
    "span",
    (v > 0 ? "+" : "") +
      (v !== 0 && Math.abs(v) < 1e-5 ? v.toPrecision(3) : fmt(v)),
    v === 0 ? "" : v > 0 === good ? "good" : "bad",
  );
}
function add(id, values) {
  const r = el("tr");
  for (const v of values) {
    const c = el("td");
    c.append(v == null ? "—" : v);
    r.append(c);
  }
  $(id).append(r);
  return r;
}
function btn(value, fn) {
  const b = el("button", value);
  b.onclick = fn;
  return b;
}
function opt(id, v, t = v) {
  $(id).add(new Option(t, v));
}
const issues = (x) => [
  ...x.checks,
  ...x.observations,
  ...(x.change_error ? [x.change_error] : []),
];
const explanation = {
  reversal: "The previous gain turned into a loss.",
  repeated_harm: "Loss increased in the two latest periods.",
  recent_harm: "Loss increased in the latest period.",
  recovery: "A prior loss reversed.",
  repeated_gain: "Loss decreased in both recent periods.",
  no_recent_pairs: "No pairs in the latest period. Check coverage and timing.",
  no_adjacent_comparison: "Two adjacent issue periods are needed.",
  mixed_or_tied: "The recent periods were mixed or tied.",
};
text(
  "scope",
  (d.as_of ? "As of " + d.as_of : "All visible records") +
    " · " +
    (d.independent_counts_checked
      ? "Period counts match the supplied register."
      : "No independent register supplied.") +
    " Lower Brier and RPS mean less error.",
);
for (const [label, n] of [
  ["Received", s.total],
  ["Scored", s.scored],
  ["Pending", s.pending],
  ["Excluded", s.excluded],
]) {
  const c = el("span", label);
  c.append(el("b", n));
  $("tiles").append(c);
}
text(
  "trials",
  d.trials + " rules · " + d.interval_checks.length + " interval checks",
);
const ruleMap = new Map(d.rules.map((r, i) => [String(i), r]));
const rowMap = new Map(d.rows.map((r) => [r.id, r]));
const rangeMap = new Map(d.interval_checks.map((r) => [r.id, r]));
for (const f of d.dimensions) {
  opt("dimension", f.field);
  opt("channelField", f.field);
  opt("slice", f.field);
}
for (const t of d.periods) opt("period", t.period);
function channels() {
  const dim = d.dimensions.find((g) => g.field === $("channelField").value);
  const segment = dim?.groups.find((g) => g.name === $("channelValue").value);
  const periods = segment ? segment.periods : d.periods;
  const equal = $("channelWeight").value === "unit";
  const get = (p, k) =>
    equal ? p?.calibration[k]?.equal_cluster : p?.calibration[k];
  const roles = ["low", "middle", "high"];
  $("channelRows").replaceChildren();
  for (const [i, p] of periods.entries()) {
    for (const k of roles) {
      const t = get(p, k),
        a = get(periods[i - 1], k);
      add("channelRows", [
        p.period,
        p.n,
        p.events,
        k,
        pct(t?.predicted),
        pct(t?.observed),
        t ? (t.gap > 0 ? "+" : "") + pct(t.gap) : "—",
        fmt(t?.contribution),
        signed(t && a ? t.contribution - a.contribution : null, false),
      ]);
    }
  }
  const last = periods.at(-1),
    prev = periods.at(-2);
  const note = $("channelNote");
  note.replaceChildren();
  if (!last?.n) {
    text("channelNote", "No scores in the last issue period.");
    return;
  }
  const status =
    last.events < 100 || (prev?.n && prev.events < 100)
      ? " Insufficient data for this comparison."
      : " Descriptive only.";
  const loss = (p) => (equal ? p.event_brier : p.brier);
  note.append(last.period + " · Brier " + fmt(loss(last)));
  if (prev?.n) {
    const changes = roles
      .map((k) => [k, get(last, k).contribution - get(prev, k).contribution])
      .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
    const [name, delta] = changes[0];
    note.append(" · Change ", signed(loss(last) - loss(prev), false));
    if (Math.abs(delta) > 1e-12)
      note.append(" · Largest movement in " + name + " ", signed(delta, false));
  } else note.append(" · No prior adjacent scores.");
  note.append(status);
}
$("channelField").onchange = () => {
  const group = d.dimensions.find((m) => m.field === $("channelField").value);
  const key = $("channelValue");
  key.replaceChildren();
  key.disabled = !group;
  if (group) {
    for (const x of group.groups) opt("channelValue", x.name);
  } else opt("channelValue", "", "All");
  channels();
};
$("channelValue").onchange = $("channelWeight").onchange = channels;
$("channelField").onchange();
let chosen = null;
function fillGroups() {
  const sub = d.dimensions.find((m) => m.field === $("dimension").value);
  if (!sub) {
    text("bridge", "No scored records available.");
    return;
  }
  const t = sub.change,
    terms = new Map(t ? t.terms.map((x) => [x.name, x]) : []);
  $("bridge").replaceChildren();
  if (!t)
    text(
      "bridge",
      "Choose a history with scores in the first and last periods.",
    );
  else
    $("bridge").append(
      t.early + " → " + t.late + " · Change in Brier ",
      signed(t.total, false),
      " · Mix ",
      signed(t.mix, false),
      " · Within ",
      signed(t.within, false),
      " · Entry / exit ",
      signed(t.entry_exit, false),
    );
  $("groupRows").replaceChildren();
  for (const g of [...sub.groups].sort((a, b) => b.loss_sum - a.loss_sum)) {
    const entry = terms.get(g.name);
    add("groupRows", [
      g.name,
      g.n,
      g.events,
      fmt(g.brier),
      fmt(g.rps),
      ...["mix", "within", "entry_exit", "total"].map((k) =>
        signed(entry?.[k], false),
      ),
      words(g.evidence),
    ]);
  }
}
function fillSlices() {
  const groups = chosen?.by_tag[$("slice").value] || {};
  $("byRule").replaceChildren();
  for (const [key, r] of Object.entries(groups).sort(
    (a, b) => b[1].n - a[1].n,
  )) {
    add("byRule", [
      key,
      r.n,
      r.events,
      r.helped,
      r.hurt,
      signed(r.brier_saved),
      signed(r.rps_saved),
      signed(r.recent.at(-2)?.brier_saved),
      signed(r.recent.at(-1)?.brier_saved),
      r.recent.at(-1)?.n ?? 0,
    ]);
  }
}
function selectRule(index) {
  chosen = ruleMap.get(index);
  $("focus").hidden = !chosen;
  if (!chosen) return;
  const r = chosen;
  [...$("ruleList").children].forEach((tr, j) =>
    tr.classList.toggle("chosen", j === Number(index)),
  );
  text("ruleName", r.name + " · " + r.kind);
  $("periodRows").replaceChildren();
  for (const p of r.periods)
    add("periodRows", [
      p.period,
      p.n,
      p.events,
      fmt(p.brier_before),
      fmt(p.brier_after),
      signed(p.brier_saved),
      signed(p.event_brier_saved),
      signed(p.rps_saved),
      words(p.evidence),
    ]);
  const evidence =
    r.recent_evidence === "descriptive"
      ? "Descriptive only."
      : "INSUFFICIENT DATA.";
  const skip = Object.entries(r.skipped)
    .map(([k, n]) => words(k) + " " + n)
    .join(" · ");
  $("decision").className =
    "note" + (r.action === "keep_testing" ? "" : " warn");
  text(
    "decision",
    [
      explanation[r.pattern],
      evidence,
      r.kind === "simulation"
        ? "This is a simulated change."
        : "These pairs use declared earlier values.",
      r.metric_or_weight_conflict
        ? "The conclusion changes with weighting or the metric."
        : "",
      "Next step · " + words(r.action) + ".",
      r.spec ? "Rule settings " + JSON.stringify(r.spec) : "",
      skip ? "Unpaired rows · " + skip : "",
    ]
      .filter(Boolean)
      .join(" "),
  );
  $("inspect").disabled = !r.summary.n;
  $("inspect").onclick = () => {
    reset();
    $("which").value = index;
    refresh();
    $("audit").scrollIntoView();
  };
  fillSlices();
}
for (const [i, r] of ruleMap) {
  opt("which", i, r.name);
  const y = r.summary;
  add("ruleList", [
    btn(r.name, () => selectRule(i)),
    r.kind,
    y.n,
    y.events,
    y.helped + " / " + y.hurt,
    signed(y.brier_saved),
    signed(y.event_brier_saved),
    signed(y.rps_saved),
    words(r.pattern),
  ]);
}
const important = [...ruleMap.entries()]
  .filter(([, r]) => r.summary.n)
  .sort(
    ([, a], [, b]) =>
      (a.periods.at(-1)?.brier_saved ?? Infinity) -
      (b.periods.at(-1)?.brier_saved ?? Infinity),
  );
for (const [i, r] of important.slice(0, 3)) {
  const b = btn("", () => {
    selectRule(i);
    $("rules").scrollIntoView();
  });
  b.append(
    el("strong", r.name + " · " + r.kind),
    el("span", explanation[r.pattern]),
    el(
      "small",
      "Latest · " +
        r.periods.at(-1).events +
        " clusters · " +
        words(r.periods.at(-1).evidence),
    ),
  );
  $("highlights").append(b);
}
$("rules").hidden = !d.rules.length;
$("slice").onchange = fillSlices;
$("dimension").onchange = fillGroups;
selectRule(important[0]?.[0] ?? "0");
fillGroups();
text(
  "warnings",
  s.clusters +
    " distinct scored clusters. " +
    d.revision_pairs +
    " aligned earlier-issue pairs. " +
    d.rows.filter((r) => r.change_error).length +
    " recorded changes failed validation. Repeated observations can inflate the apparent sample.",
);
for (const [k, n] of Object.entries({ ...s.checks, ...s.observations })) {
  const b = btn(words(k) + " · " + n, () => {
    reset();
    $("find").value = k;
    refresh();
    $("audit").scrollIntoView();
  });
  $("quality").append(b);
}
$("intervalPanel").hidden = !d.interval_checks.length;
const range = (v) => fmt(v.minimum) + " – " + fmt(v.maximum);
for (const c of d.interval_checks) {
  const { brier: a, rps: b } = c.bounds;
  add("bounds", [
    btn(c.id, () => {
      reset();
      $("find").value = c.id;
      refresh();
      inspect(rowMap.get(c.id));
      $("audit").scrollIntoView();
    }),
    range(a),
    fmt(a.published),
    words(a.verdict),
    range(b),
    words(b.verdict),
  ]);
}
$("sensitivity").hidden = !d.order_check;
for (const v of [...(d.order_check?.points || [])].sort(
  (a, b) => b.spread - a.spread,
))
  add("ties", [
    pct(v.probability),
    v.n,
    pct(v.estimates.supplied),
    pct(v.estimates.reversed),
    pct(v.estimates.pooled),
    pct(v.spread),
  ]);
$("regrading").hidden = !d.regrading;
$("verdict").parentElement.hidden = !d.regrading && !d.range_stress;
$("edges").hidden = !d.range_stress;
for (const o of Array.from($("verdict").options)) {
  if (o.value && !(o.value === "edge" ? d.range_stress : d.regrading))
    o.remove();
}
if (d.range_stress) {
  const g = d.range_stress;
  text(
    "edgeNote",
    g.brier.all.n +
      " eligible forecasts with ordered, non-overlapping ranges. " +
      g.brier.all.changed +
      " change labels. Coverage and forecast probabilities are fixed within each comparison.",
  );
  for (const x of [g.brier, ...g.savings]) {
    const gain = x !== g.brier;
    const value = (v) => (gain ? signed(v) : fmt(v));
    add("edgeRows", [
      gain ? x.name + " · saved" : "Issued Brier",
      x.all.n,
      x.all.changed,
      value(x.all.issued),
      value(x.all.edge),
      x.covered.n,
      value(x.covered.issued),
      value(x.covered.edge),
    ]);
  }
  $("inspectEdge").disabled = !g.brier.all.changed;
  $("inspectEdge").onclick = () => {
    reset();
    $("verdict").value = "edge";
    refresh();
    $("audit").scrollIntoView();
  };
}
if (d.regrading) {
  const g = d.regrading;
  text(
    "regradeNote",
    g.brier.n +
      " of " +
      s.scored +
      " scored records have two archived verdicts. The first row shows issued loss (lower is better). Rule rows show savings (higher is better).",
  );
  for (const x of [g.brier, ...g.savings]) {
    const gain = x !== g.brier;
    const number = (v) => (gain ? signed(v) : fmt(v));
    add("regraded", [
      gain ? x.name + " · saved" : "Issued Brier",
      x.n,
      x.clusters,
      number(x.original),
      number(x.revised),
      number(x.primary),
      signed(x.definition, gain),
      signed(x.endpoint, gain),
      x.label_changes,
      x.endpoint_changes,
    ]);
  }
  for (const [id, value, n] of [
    ["inspectFlip", "flip", g.brier.label_changes],
    ["inspectEndpoint", "endpoint", g.brier.endpoint_changes],
  ]) {
    $(id).disabled = !n;
    $(id).onclick = () => {
      reset();
      $("verdict").value = value;
      refresh();
      $("audit").scrollIntoView();
    };
  }
}
function verdictMatch(r) {
  const f = $("verdict").value,
    v = r.regrade;
  if (!f) return true;
  if (f === "edge") return r.edge_winner != null && r.edge_winner !== r.winner;
  if (!v) return false;
  return (
    f === "common" ||
    (f === "flip" ? v.original !== v.revised : v.revised !== r.winner)
  );
}
let page = 0,
  rows = [],
  pairs = new Map();
function reset() {
  for (const k of ["period", "which", "find", "verdict"]) $(k).value = "";
}
text(
  "coverage",
  "Input by issue period · " +
    Object.entries(d.input_counts)
      .map(([w, n]) => w + " (" + n + ")")
      .join(" · ") +
    ". Versions with different inputs or dates cannot establish causality.",
);
function inspect(r) {
  const panel = $("detail");
  panel.replaceChildren();
  if (!r) {
    panel.append("No matching records.");
    return;
  }
  const p = pairs.get(r.id);
  panel.append(
    el("strong", r.id + " · " + r.status + " · " + r.issued_at),
    el(
      "div",
      "Tags · " +
        Object.entries(r.tags)
          .map(([k, v]) => k + " = " + v)
          .join(" · "),
    ),
  );
  if (r.scenarios)
    panel.append(
      el(
        "div",
        "Low to high · " +
          r.scenarios
            .map((t) => t.label + " (" + t.target + ") " + pct(t.probability))
            .join(" / "),
      ),
    );
  if (r.status === "scored")
    panel.append(
      el(
        "div",
        "Actual " + r.actual + " · " + r.winner + " · Known " + r.resolved_at,
      ),
    );
  if (p)
    panel.append(
      el(
        "div",
        "Before " +
          p.before.map(pct).join(" / ") +
          " → After " +
          p.after.map(pct).join(" / "),
      ),
      el(
        "div",
        "Brier " +
          fmt(p.brier_before) +
          " → " +
          fmt(p.brier_after) +
          " · RPS " +
          fmt(p.rps_before) +
          " → " +
          fmt(p.rps_after),
      ),
    );
  if (r.edge_winner) {
    const bands = r.scenarios
      .map((s) => s.label + " [" + r.source_ranges[s.label].join(", ") + "]")
      .join(" / ");
    panel.append(
      el("div", "Source ranges · " + bands),
      el(
        "div",
        "Using the nearer edges " +
          r.edge_cutoffs.join(" and ") +
          " → " +
          r.edge_winner +
          " · Inside " +
          (r.matching_ranges.join(", ") || "none of the ranges"),
      ),
    );
  }
  if (r.regrade) {
    const v = r.regrade;
    panel.append(
      el(
        "div",
        "Archived observation " +
          v.actual +
          " · " +
          v.original +
          " → " +
          v.revised +
          " · Known " +
          v.known_at +
          " · Primary " +
          r.winner,
      ),
    );
  }
  if (r.change_known_at)
    panel.append(
      el("div", "Earlier distribution recorded by " + r.change_known_at),
    );
  if (r.score_delta)
    panel.append(
      el(
        "div",
        "Loss versus earlier issue " +
          r.earlier.id +
          " · Brier " +
          fmt(r.score_delta.brier) +
          " · RPS " +
          fmt(r.score_delta.rps) +
          " (negative is lower)",
      ),
    );
  const c = rangeMap.get(r.id);
  if (c)
    panel.append(
      el(
        "div",
        "Prior ranges · " +
          c.before_ranges.map((t) => t.map(pct).join("–")).join(" / ") +
          " · " +
          c.name,
      ),
    );
  if (r.unavailable) panel.append(el("div", r.unavailable));
  for (const key of issues(r))
    panel.append(
      el("div", Object.hasOwn(d.explanations, key) ? d.explanations[key] : key),
    );
}
function draw() {
  $("records").replaceChildren();
  const pack = rows.slice(page * 12, page * 12 + 12);
  for (const r of pack) {
    const p = pairs.get(r.id);
    add("records", [
      btn(r.id, () => inspect(r)),
      r.group,
      r.issued_at.slice(0, 10),
      r.status,
      r.winner ?? "—",
      fmt(p?.brier_before ?? r.brier),
      signed(p?.brier_saved),
      words(issues(r)[0] ?? "—"),
    ]);
  }
  inspect(pack[0]);
  text(
    "count",
    rows.length
      ? page * 12 + 1 + "–" + (page * 12 + pack.length) + " of " + rows.length
      : "0 records",
  );
  $("prev").disabled = !page;
  $("next").disabled = (page + 1) * 12 >= rows.length;
}
function refresh() {
  const r = ruleMap.get($("which").value),
    m = $("period").value,
    query = $("find").value.toLowerCase().trim();
  pairs = new Map((r?.pairs || []).map((p) => [p.id, p]));
  rows = (r ? r.pairs.map((p) => rowMap.get(p.id)) : d.rows).filter(
    (x) =>
      verdictMatch(x) &&
      (!m || x.period === m) &&
      (!query ||
        [x.id, x.event_id, x.group, ...Object.values(x.tags), ...issues(x)]
          .join(" ")
          .toLowerCase()
          .includes(query)),
  );
  rows.sort((a, b) =>
    r
      ? pairs.get(a.id).brier_saved - pairs.get(b.id).brier_saved
      : (b.brier ?? -1) - (a.brier ?? -1),
  );
  page = 0;
  draw();
}
$("verdict").onchange =
  $("which").onchange =
  $("period").onchange =
  $("find").oninput =
    refresh;
$("reset").onclick = () => {
  reset();
  refresh();
};
$("prev").onclick = () => {
  page--;
  draw();
};
$("next").onclick = () => {
  page++;
  draw();
};
refresh();
