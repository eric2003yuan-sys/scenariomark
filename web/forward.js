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
// Preserve small signed changes. Display bounds conservatively, never rounded upward.
function scoreText(value, lowerBound = false) {
  const tiny = value !== 0 && Math.abs(value) < 1e-5;
  const places = tiny
    ? Math.min(15, 2 - Math.floor(Math.log10(Math.abs(value))))
    : 5;
  const scale = 10 ** places;
  return show(lowerBound ? Math.floor(value * scale) / scale : value, places);
}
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
        scoreText(r.gain) +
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
  countToken++;
  activeBatch = null;
  clearScores();
  $("controlGrid").replaceChildren();
  $("demoGuide").hidden = true;
  $("pasteTotals").open = false;
  $("totalsText").value = $("countsFile").value = "";
  $("new").hidden = true;
  $("status").className = "note";
}
function message(text, isError = false) {
  clearResult();
  put("status", text);
  if (isError) $("status").classList.add("error");
}
// Compare normalized home aggregates only. Never infer identical fixtures from a match.
const publishedHome = new Map(),
  exampleHome = new Map();
parseHome(seed.original, publishedHome);
parseHome(seed.demo, exampleHome);
let previousHome = new Map();

function checkBatches(months, profiles, origin, asOf) {
  const local = origin === "local";
  const known = new Map();
  for (const [month, signature] of [
    ...publishedHome,
    ...(local ? previousHome : []),
    ...profiles,
  ]) {
    if (!known.has(signature) || known.get(signature) > month)
      known.set(signature, month);
  }
  const examples = new Set(exampleHome.values());
  for (const m of months) {
    const id = profiles.get(m.month),
      source = known.get(id);
    const notes = [];
    if (m.month > asOf)
      notes.push("Future month in UTC. Check the year and date.");
    if (m.month === asOf)
      notes.push("This UTC month is still open. Check again after settlement.");
    if (m.historyOnly) notes.push("Historical replay only.");
    if (examples.has(id))
      notes.push("Home totals match the fictional template.");
    if (publishedHome.has(m.month) && publishedHome.get(m.month) !== id)
      notes.push(
        "Home rows differ from the published month. Reference offsets are unchanged.",
      );
    if (source !== m.month)
      notes.push(
        "Home totals match " +
          source +
          ". Check the month label and whether these are the same fixtures.",
      );
    if (local && previousHome.has(m.month))
      notes.push(
        previousHome.get(m.month) === id
          ? "Repeated home totals from the previous file. Do not count twice."
          : "Revised home totals for the same month. Replace the earlier result.",
      );
    if (m.jointMismatch)
      notes.push(
        "Three-way check withheld. Match counts or outcome totals disagree.",
      );
    const status = notes.length ? "Check before use" : "Unverified";
    m.review = { status, notes, asOfUTC: asOf };
  }
}

function metric(v) {
  if (!v) return "—";
  const value = v.capped ? "≥ " + scoreText(v.lower, true) : scoreText(v.mean);
  if (v.verdict === "unclear") return ["Unclear · " + value, ""];
  return v.verdict === "lower loss"
    ? ["Better · " + value, "good"]
    : ["Worse · " + value, "bad"];
}
// One receipt per visible batch. A new import invalidates every old control.
let activeBatch = null,
  countReceipt = null,
  countToken = 0;

function clearScores() {
  receipt = countReceipt = null;
  $("fresh").replaceChildren();
  $("call").replaceChildren();
  $("export").hidden = $("saveCounts").hidden = $("scoreOutput").hidden = true;
}

function countMessage(label, text, kind = "") {
  put("countChip", label);
  $("countChip").className = "chip " + kind;
  put("countStatus", text);
  $("countStatus").className = "note " + (kind === "hold" ? "error" : kind);
}

function countLine(r) {
  switch (r.status) {
    case "matched":
      return "Counts match";
    case "missing_data":
      return "Missing month · no forecast rows";
    case "missing_total":
      return "Source total needed";
    case "short":
      return num(-r.difference) + " missing";
    case "extra":
      return num(r.difference) + " extra";
    default:
      return "Unchecked";
  }
}

function buildCountGrid(check) {
  const grid = $("controlGrid");
  grid.replaceChildren();
  for (const r of check.rows) {
    const host = el("div", "", "controlRow");
    const field = (label, content, tag = "div") => {
      const e = el(tag);
      e.append(el("b", label), content);
      return e;
    };
    const input = el("input");
    input.type = "text";
    input.inputMode = "numeric";
    input.autocomplete = "off";
    input.placeholder = "Enter total";
    input.value = r.expected === null ? "" : String(r.expected);
    input.dataset.month = r.month;
    input.id = "total-" + r.month;
    input.setAttribute("aria-label", "Independent count for " + r.month);
    input.disabled = r.actual === null;
    input.oninput = manualCounts;
    host.append(
      field("Month", r.month),
      field("Imported", r.actual === null ? "No rows" : num(r.actual)),
      field("Independent total", input, "label"),
      field("Count check", el("output")),
    );
    grid.append(host);
  }
}

function refreshCounts(counts, rebuild = true) {
  if (!activeBatch) return;
  clearScores();
  const batch = activeBatch;
  const check = compareCounts(batch.display, counts, batch.later);
  if (rebuild) buildCountGrid(check);
  const grid = $("controlGrid").children;
  check.rows.forEach((r, index) => {
    const line = grid[index];
    line.className =
      "controlRow " +
      (r.hold ? "hold" : r.status === "matched" ? "match" : "unchecked");
    line.querySelector("output").textContent = countLine(r);
    line.querySelector("input").setAttribute("aria-invalid", String(r.hold));
  });
  const skipped = check.excluded.length
    ? " Earlier totals outside this replay: " + check.excluded.join(", ") + "."
    : "";
  const allowed = new Set(
    check.rows.filter((x) => !x.hold).map((x) => x.month),
  );
  const visible = batch.display.filter((x) => allowed.has(x.month));
  if (check.status === "hold") {
    countMessage(
      "On hold",
      "Scores withheld for " +
        check.held.join(", ") +
        ". Check the export and independent register." +
        (visible.length ? " Only matched months are shown below." : "") +
        skipped,
      "hold",
    );
  } else if (check.status === "matched") {
    countMessage(
      "Counts match",
      "All displayed months match the independent totals. Check the model version and settlement window before using the result." +
        skipped,
    );
  } else {
    countMessage(
      "Unchecked",
      "No independent totals supplied. Results are provisional. An omitted band can reverse the conclusion.",
      "unchecked",
    );
  }
  $("scoreOutput").hidden = !visible.length;
  renderMonths(visible);
  if (check.status === "hold") {
    countReceipt = {
      schema: "scenariomark.counts.v1",
      origin: batch.meta.origin,
      evidence: "unverified",
      coverage: check,
    };
    $("saveCounts").hidden = false;
  } else {
    receipt = { ...batch.meta, coverage: check, months: visible };
    $("export").hidden = false;
  }
}

function invalidateCounts(label, reason) {
  clearScores();
  $("controlGrid").replaceChildren();
  countMessage(label, reason, "hold");
}

function manualCounts() {
  countToken++;
  $("totalsText").value = "";
  $("demoGuide").hidden = true;
  const counts = new Map();
  let invalid = false;
  for (const input of $("controlGrid").querySelectorAll("input")) {
    const label = input.closest(".controlRow").querySelector("output");
    input.removeAttribute("aria-invalid");
    label.textContent = "Waiting";
    if (!input.value.trim()) continue;
    try {
      counts.set(input.dataset.month, readExpected(input.value));
    } catch {
      invalid = true;
      label.textContent = "Invalid total";
      input.setAttribute("aria-invalid", "true");
    }
  }
  if (invalid) {
    clearScores();
    countMessage(
      "On hold",
      "Use positive whole numbers without commas. Correct the highlighted totals before scoring.",
      "hold",
    );
    return;
  }
  refreshCounts(counts, false);
}

function applyCountText(text) {
  if (!activeBatch) return;
  $("demoGuide").hidden = true;
  try {
    const counts = parseCounts(text);
    refreshCounts(counts);
    $("totalsText").value = "";
  } catch (e) {
    invalidateCounts(
      "On hold",
      e.message +
        " No scores are available until you fix or clear these totals.",
    );
  }
}

$("clearCounts").onclick = () => {
  countToken++;
  $("demoGuide").hidden = true;
  $("totalsText").value = $("countsFile").value = "";
  refreshCounts(null);
};
$("chooseCounts").onclick = () => $("countsFile").click();
$("countsFile").onchange = async () => {
  const file = $("countsFile").files[0];
  if (!file || !activeBatch) return;
  const request = ++countToken;
  $("totalsText").value = $("countsFile").value = "";
  $("demoGuide").hidden = true;
  invalidateCounts("Reading", "Checking totals locally…");
  try {
    if (file.size > 5000000) throw Error("Choose a totals file under 5 MB.");
    const text = await file.text();
    if (request === countToken) applyCountText(text);
  } catch (e) {
    if (request === countToken) invalidateCounts("On hold", e.message);
  }
};
$("totalsText").oninput = () => {
  countToken++;
  $("demoGuide").hidden = true;
  invalidateCounts(
    "Pending",
    "Totals edited. Check or clear them before reading scores.",
  );
};
$("applyTotals").onclick = () => {
  countToken++;
  applyCountText($("totalsText").value);
};
$("countsTemplate").onclick = () => {
  if (!activeBatch) return;
  const lines = activeBatch.display.map((m) => m.month + ",");
  download(
    "independent-monthly-totals.csv",
    [COUNT_HEADER, ...lines].join("\n") + "\n",
    "text/csv",
  );
};
$("saveCounts").onclick = () => {
  if (countReceipt)
    download(
      "monthly-counts-only.json",
      JSON.stringify(countReceipt, null, 2) + "\n",
      "application/json",
    );
};

function demoCoverage(complete) {
  token++;
  $("raw").value = "";
  loadTable(
    complete ? seed.complete : seed.missing,
    "synthetic",
    parseCounts(seed.totals),
  );
  $("demoGuide").hidden = false;
  put(
    "demoText",
    complete
      ? "Fictional example · The restored 3,000 matches bring the total to 5,000. The broad correction now shows higher loss."
      : "Fictional example · The register has 5,000 matches. The export has only 2,000. The missing 40–50% band would reverse the result.",
  );
  put(
    "restoreBand",
    complete ? "Remove the band again" : "Restore the missing band",
  );
  $("restoreBand").onclick = () => demoCoverage(!complete);
  $("countPanel").scrollIntoView({ block: "start" });
}
$("lossDemo").onclick = () => demoCoverage(false);
$("countLink").onclick = (event) => {
  if (activeBatch) return;
  event.preventDefault();
  demoCoverage(false);
};

function renderMonths(display) {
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
    const cells = $("fresh").lastElementChild.children;
    const labels = [
      "Month",
      "Home forecasts",
      "Overall gap",
      "50–60% count",
      "50–60% gap",
      "+3.13 pp · all",
      "+3.13 pp · band",
      "+6.44 pp · band",
    ];
    Array.from(cells).forEach((cell, i) => (cell.dataset.title = labels[i]));
    const x = el("p");
    x.append(
      el(
        "strong",
        m.month + " · " + m.review.status + " · " + m.bins + " supplied bands",
      ),
    );
    if (m.review.notes.length)
      x.append(el("br"), el("strong", m.review.notes.join(" ")));
    x.append(el("br"));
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
}

function loadTable(body, origin = "local", totals = null) {
  clearResult();
  try {
    const profiles = new Map();
    const doc = parseHome(body, profiles);
    const asOf = new Date().toISOString().slice(0, 7);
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
    checkBatches(display, profiles, origin, asOf);
    const historical = display.every((m) => m.historyOnly);
    const omittedRevisions = fresh
      ? doc.excludedMonths.filter(
          (month) =>
            profiles.has(month) &&
            publishedHome.has(month) &&
            profiles.get(month) !== publishedHome.get(month),
        )
      : [];
    put(
      "status",
      label +
        explain +
        (omittedRevisions.length
          ? " Excluded changed historical home rows for " +
            omittedRevisions.join(", ") +
            "."
          : "") +
        (doc.ignored ? " Ignored " + doc.ignored + " rows outside 1X2." : "") +
        " Results replace the previous file. Dates and matching totals cannot verify independent fixtures.",
    );
    put(
      "resultTitle",
      !historical
        ? "Results by month"
        : "How the fixed shifts scored on earlier matches",
    );
    const meta = {
      schema: "scenariomark.forward.v1",
      origin,
      mode: historical ? "historical" : "later",
      evidence: "unverified",
      omittedRevisions,
      ignoredOtherMarkets: doc.ignored,
      rule: "September 2026, frozen",
      homeShifts: [0.0313, 0.0644],
      units: "probabilities and mean Brier saved",
      omittedHistory: fresh
        ? doc.excludedMonths
        : doc.excludedMonths.filter((x) => x <= "2026-09"),
    };
    activeBatch = { display, meta, later: fresh };
    refreshCounts(totals);
    if (origin === "local") previousHome = profiles;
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
$("raw").oninput = () => {
  token++;
  message("Input changed. Run the check to see the updated results.");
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
  previousHome.clear();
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

if (location.hash === "#counts") demoCoverage(false);
