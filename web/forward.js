const $ = (id) => document.getElementById(id),
  put = (id, t) => {
    $(id).textContent = t;
  };
// An offline copy should never reload itself when a user has entered new rows.
if (location.protocol === "file:") {
  $("offline").hidden = true;
  for (const link of document.querySelectorAll(
    'a[href="index.html"],a[href="calibration.html"]',
  )) {
    link.href = new URL(
      link.getAttribute("href"),
      "https://eric2003yuan-sys.github.io/scenariomark/",
    ).href;
  }
}
const seed = JSON.parse($("data").textContent),
  pre = seed.pre;
const num = (n) => n.toLocaleString("en-US");
const show = (v, places = 2) =>
  Math.abs(v) < 0.5 * Math.pow(10, -places)
    ? (0).toFixed(places)
    : (v > 0 ? "+" : "−") + Math.abs(v).toFixed(places);
const pct = (v) => (100 * v).toFixed(2) + "%";
const pp = (v, k = 2) => show(v * 100, k);
const signed = (v) => (v > 1e-12 ? "good" : v < -1e-12 ? "bad" : "");
function el(tag, s = "", cls = "") {
  const a = document.createElement(tag);
  a.textContent = s;
  a.className = cls;
  return a;
}
function row(id, values, style = "") {
  const r = el("tr", "", style);
  for (const v of values) {
    const cell = el("td");
    if (Array.isArray(v)) {
      cell.textContent = v[0];
      cell.className = v[1];
    } else cell.textContent = v;
    r.append(cell);
  }
  $(id).append(r);
}
for (const [name, label] of [
  ["sep", "Sep"],
  ["oct", "Oct"],
  ["nov", "1–18 Nov"],
]) {
  const group = el("div", "", "pair");
  group.append(el("strong", label));
  for (const k of ["all", "target"]) {
    const gap = pre.focus[name][k].gap;
    const ln = el("div", "", "line"),
      rail = el("div", "", "rail"),
      fill = el("i");
    fill.style.width = (gap / 0.07) * 100 + "%";
    rail.append(fill);
    ln.append(rail, el("b", pp(gap)));
    group.append(ln);
  }
  $("lines").append(group);
}
function scoreTable(mode) {
  const target = mode === "target";
  for (const b of $("views").children)
    b.setAttribute("aria-pressed", String(b.dataset.id === mode));
  $("scores").replaceChildren();
  const lens = ["oct", "nov", "later"];
  const definition = target
    ? [
        ["No change", null],
        ["Full band gap · +6.44 pp", "target"],
        ["Half band gap · +3.22 pp", "half"],
        ["Overall gap · +3.13 pp", "shared"],
        ["Estimated outside band · +2.70 pp", "other"],
      ]
    : [
        ["No change", null],
        ["50–60% only · +6.44 pp", "local"],
        ["50–60% only · +3.13 pp", "pooled_local"],
        ["All home forecasts · +3.13 pp", "broad"],
        ["30–50% only · +3.13 pp", "middle"],
      ];
  row(
    "scores",
    ["Matches in score", ...lens.map((m) => num(pre.focus[m][mode].n))],
    "total",
  );
  for (const [title, k] of definition) {
    const cells = lens.map((m) => {
      if (!k) return "0.00000";
      const v = target
        ? pre.focus[m].target.trial[k].mean_saved
        : pre.policy[m][k].gain;
      return [show(v, 5), signed(v)];
    });
    row(
      "scores",
      [title, ...cells],
      k === (target ? "shared" : "broad") ? "total" : "",
    );
  }
  put(
    "scoreNote",
    target
      ? "A full correction hurt in October and helped in November. All three smaller shifts improved the home-win score in each period. Even the +2.70 pp estimate trained outside this band helped in both. This does not identify a uniquely best shift."
      : "Every row uses the same monthly denominator. Applying +3.13 pp across the schedule saved about 0.00096 per match versus 0.00019 if limited to 50–60%. The wider rule reaches more fixtures. Gains can reverse on new matches.",
  );
}
for (const b of $("views").children) b.onclick = () => scoreTable(b.dataset.id);
scoreTable("target");
function bandRisk(groups, total) {
  const hurt = groups.filter((t) => t.verdict === "higher loss");
  const uncertain = groups.filter((t) => t.verdict === "unclear").length;
  const count = hurt.reduce((s, t) => s + t.scope, 0);
  const bands = hurt
    .map((t) => t.bin * 10 + "–" + (t.bin + 1) * 10 + "%")
    .join(", ");
  const main = count
    ? "Higher average loss in " +
      bands +
      ". These bands contain " +
      num(count) +
      " of " +
      num(total) +
      " matches (" +
      ((100 * count) / total).toFixed(1) +
      "%). These counts describe exposure to the affected groups. Individual results can differ."
    : "No band was clearly worse at the precision of the supplied numbers.";
  return (
    main +
    (uncertain ? " " + uncertain + " band(s) have an uncertain sign." : "")
  );
}
function distribution() {
  const m = $("period").value,
    f = pre.focus[m];
  put(
    "mix",
    "The 30–50% bands account for " +
      (f.middle.share * 100).toFixed(1) +
      "% of the net home-win shortfall (" +
      show(f.middle.res, 1) +
      " wins). The 50–60% band accounts for " +
      (f.target.share * 100).toFixed(1) +
      "% (" +
      show(f.target.res, 1) +
      ").",
  );
  $("dist").replaceChildren();
  const shifts = pre.distribution[m].map((t) => ({
    bin: t.bin,
    scope: t.n,
    verdict:
      t.high < 0.01565
        ? "higher loss"
        : t.low > 0.01565
          ? "lower loss"
          : "unclear",
  }));
  put(
    "exposure",
    "Uniform +3.13 pp replay. " +
      bandRisk(shifts, f.all.n) +
      (m === "all"
        ? " Choose 1–18 November to check where the average hides a reversal."
        : ""),
  );
  for (const t of pre.distribution[m])
    row(
      "dist",
      [
        t.bin * 10 + "–" + (t.bin + 1) * 10 + "%" + (t.n < 100 ? " *" : ""),
        num(t.n),
        pct(t.p),
        pct(t.y),
        pp(t.gap),
        show(t.res, 1),
        [
          show(0.0626 * t.gap - 0.0313 ** 2, 6),
          signed(0.0626 * t.gap - 0.0313 ** 2),
        ],
      ],
      t.bin === 5 ? "special" : "",
    );
  const a = f.all;
  row(
    "dist",
    [
      "All bands",
      num(a.n),
      pct(a.p),
      pct(a.y),
      pp(a.gap),
      show(a.res, 1),
      [
        show(0.0626 * a.gap - 0.0313 ** 2, 6),
        signed(0.0626 * a.gap - 0.0313 ** 2),
      ],
    ],
    "total",
  );
}
$("period").onchange = distribution;
distribution();
function compute() {
  const box = $("result");
  box.replaceChildren();
  box.className = "note";
  try {
    const r = hurdle(
      $("n").value,
      $("p").value,
      $("shift").value,
      $("wins").value,
    );
    box.append(
      el(
        "strong",
        "At least " +
          (r.lo === r.hi ? num(r.lo) : num(r.lo) + "–" + num(r.hi)) +
          " home wins to reduce loss",
      ),
    );
    box.append(
      el(
        "div",
        "The break-even rate is about " +
          (r.midpoint * 100).toFixed(3) +
          "%. The win count must strictly exceed the break-even value. The count allows for a mean rounded to 0.01 percentage points.",
      ),
    );
    if (r.stat !== null) {
      const label = r.strong
        ? "Lower loss"
        : r.weak
          ? "Higher loss"
          : "Too close to call";
      const text =
        label +
        " · " +
        num(r.stat) +
        " home wins. Estimated Brier saved " +
        show(r.gain, 5) +
        ".";
      box.append(el("div", text, r.strong ? "good" : r.weak ? "bad" : ""));
    }
  } catch (e) {
    box.className = "note error";
    put("result", e.message);
  }
}
function populate(month) {
  const v = month ? pre.focus[month].target : null;
  $("n").value = v ? v.n : "";
  $("p").value = v ? (v.p * 100).toFixed(2) : "";
  $("wins").value = v ? v.obsLo : "";
  compute();
}
for (const b of ["oct", "nov"]) $(b).onclick = () => populate(b);
$("blank").onclick = () => populate(null);
for (const n of ["n", "p", "shift", "wins"]) $(n).oninput = compute;
compute();
const joint = seed.joint.later.equal;
function showNovember() {
  $("period").value = "nov";
  distribution();
  $("bands").scrollIntoView({ block: "start" });
}
$("showNov").onclick = showNovember;
function followReplayLink() {
  if (location.hash === "#november") showNovember();
}
window.addEventListener("hashchange", followReplayLink);
followReplayLink();
$("joint").append(
  el(
    "p",
    "On " +
      num(joint.n) +
      " later matches the estimated change in the average of three Brier losses, before projection, is " +
      show(joint.gain, 6) +
      " saved per match. Allowing for rounding gives a conservative lower bound of " +
      show(Math.floor(joint.coarse_lower * 1e6) / 1e6, 6) +
      " for a shift followed by Euclidean projection. This is an arithmetic bound for these rows only. Actual projected scores require the original triplets.",
  ),
);
$("joint").append(
  el(
    "p",
    "With the same match set for all three outcomes, compute the binary saving separately for each signed offset and average the three. The squared distance between a probability vector and the one-hot result cannot increase when we project to the nearest point in the probability simplex. This argument does not apply to arbitrary normalization or a change only inside one home band.",
  ),
);
$("joint").append(
  el(
    "p",
    "The three original totals agree on match count, and implied home, draw and away wins sum to the same denominator. We still cannot verify each original vector from marginal summaries. Confirm the match set, sum-to-one constraint and the number of boundary adjustments locally before acting.",
  ),
);
let receipt = null,
  token = 0;
function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = el("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
function clearResult() {
  receipt = null;
  $("new").hidden = true;
  $("fresh").replaceChildren();
  $("call").replaceChildren();
  $("status").className = "note";
}
function message(text, isError = false) {
  clearResult();
  put("status", text);
  if (isError) $("status").classList.add("error");
}
function metric(v) {
  if (!v) return "—";
  if (v.capped)
    return [
      "≥ " + show(Math.floor(v.lower * 1e5) / 1e5, 5),
      v.lower > 0 ? "good" : "",
    ];
  return [
    show(v.mean, 5) + (v.verdict === "unclear" ? " ?" : ""),
    v.verdict === "unclear" ? "" : signed(v.mean),
  ];
}
function loadTable(body, origin = "local") {
  clearResult();
  try {
    const doc = parseHome(body);
    const fresh = doc.months.length > 0;
    const display = fresh ? doc.months : doc.replay;
    if (!display.length) {
      message(
        "No evaluation rows. September 2026 sets the rules. Choose a table with at least one home-win band from October 2026 or later.",
      );
      return;
    }
    const label =
      origin === "synthetic"
        ? "Fictional demonstration. "
        : origin === "published"
          ? "Published 1X2 example. "
          : "Local calculation. ";
    const explain = fresh
      ? "Only December 2026 and later rows appear below. Earlier rows never count toward the new test. December is historical. Confirm the timing and completeness of any later batch."
      : "Historical replay only. The original September offsets stay fixed. October and November rows are scored separately from any new data.";
    put("status", label + explain);
    put(
      "resultTitle",
      fresh
        ? "Results by month"
        : "How the fixed shifts scored on earlier matches",
    );
    for (const m of display) {
      row("fresh", [
        m.month,
        num(m.all.n),
        pp(m.all.gap) + " pp",
        m.band ? num(m.band.n) : "—",
        m.band ? pp(m.band.gap) + " pp" : "—",
        metric(m.wide),
        metric(m.narrow),
        metric(m.larger),
      ]);
      const x = el("p");
      x.append(el("strong", m.month + " · " + m.bins + " supplied bands · "));
      x.append(
        m.wide.verdict === "unclear"
          ? "The broad rule is inconclusive."
          : m.wide.verdict === "higher loss"
            ? "The broad rule would increase loss on this batch."
            : "The broad rule would reduce loss on this batch.",
      );
      if (m.wide.capped)
        x.append(
          " Some forecasts might exceed 100%. The ≥ figure is a lower bound with clipping.",
        );
      if (m.outside && m.band) {
        x.append(
          " Outside the band, " +
            num(m.outside.scope) +
            " matches show a gap of " +
            pp(m.outside.observedMinusForecast, 3) +
            " pp. The unclipped break-even gap is " +
            (m.outside.threshold * 100).toFixed(3) +
            " pp.",
        );
        x.append(
          m.outside.verdict === "lower loss"
            ? " The same shift also helped outside 50–60%."
            : m.outside.verdict === "higher loss"
              ? " The same shift hurt outside 50–60%."
              : " The extra benefit outside the selected band is unresolved.",
        );
      } else
        x.append(
          " The file does not support a comparison of the band with other bands.",
        );
      x.append(" " + bandRisk(m.bandChanges, m.all.n));
      if (m.insufficient)
        x.append(" Insufficient data in at least one required group.");
      if (m.historyOnly) x.append(" Historical replay only.");
      if (m.joint) {
        if (m.joint.probabilityTotalsConsistent)
          x.append(
            " If all three outcomes cover the same matches, the projected three-way saving has a lower bound of " +
              show(Math.floor(m.joint.lower * 1e6) / 1e6, 6) +
              ".",
          );
        else
          x.append(
            " The three mean forecasts do not sum to one within rounding. Resolve the mismatch before any three-way review.",
          );
      }
      $("call").append(x);
    }
    receipt = {
      schema: "scenariomark.forward.v1",
      origin,
      mode: fresh ? "later" : "historical",
      rule: "September 2026, frozen",
      homeShifts: [0.0313, 0.0644],
      units: "probabilities and mean Brier saved",
      omittedHistory: fresh
        ? doc.excludedMonths
        : doc.excludedMonths.filter((x) => x <= "2026-09"),
      months: display,
    };
    $("new").hidden = false;
  } catch (e) {
    message(e.message, true);
  }
}
$("choose").onclick = () => $("files").click();
$("files").onchange = async () => {
  const f = $("files").files[0];
  if (!f) return;
  $("files").value = "";
  $("raw").value = "";
  const now = ++token;
  message("Reading the selected file on this device…");
  try {
    if (f.size > 5000000) throw Error("Choose a summary file under 5 MB.");
    const text = await f.text();
    if (now === token) loadTable(text);
  } catch (e) {
    if (now === token) message(e.message, true);
  }
};
$("run").onclick = () => {
  token++;
  loadTable($("raw").value);
};
$("published").onclick = () => {
  token++;
  $("raw").value = "";
  loadTable(seed.original, "published");
};
$("demo").onclick = () => {
  token++;
  $("raw").value = "";
  loadTable(seed.demo, "synthetic");
};
$("reset").onclick = () => {
  token++;
  $("raw").value = $("files").value = "";
  message("Local data cleared. No new observations are loaded.");
};
$("template").onclick = () =>
  download("synthetic-monthly-example.csv", seed.demo, "text/csv");
$("export").onclick = () => {
  if (receipt)
    download(
      "monthly-check.json",
      JSON.stringify(receipt, null, 2) + "\n",
      "application/json",
    );
};
