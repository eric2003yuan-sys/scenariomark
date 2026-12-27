"use strict";

const $ = (id) => document.getElementById(id);
const put = (id, v) => {
  $(id).textContent = v;
};
const el = (tag, value = "", cls = "") => {
  const n = document.createElement(tag);
  n.textContent = value;
  n.className = cls;
  return n;
};
const source = JSON.parse($("data").textContent);
const mark = (x) => (x == null ? "—" : x.toFixed(4)),
  sign = (x) => (x == null ? "—" : (x > 0 ? "+" : "") + mark(x));
const mean = (rows, f) => (rows.length ? rows.reduce((a, r) => a + f(r), 0) / rows.length : null);
const fields = [
  "event_id,event_date,p_low,p_mid,p_high",
  "event_id,event_date,p_low,p_mid,p_high",
  "event_id,event_date,actual",
  "event_id,event_date,actual",
];
const example = [
  "order-01,2026-01-06,0.2222,0.4444,0.3333\norder-02,2026-01-09,0.3,0.4,0.3\norder-03,2026-01-10,0.25,0.6,0.15",
  "order-01,2026-01-07,0.3,0.5,0.2\norder-02,2026-01-09,0.15,0.65,0.2\norder-03,2026-01-10,0.4,0.4,0.2",
  "order-01,2026-01-07,-2\norder-02,2026-01-09,0\norder-03,2026-01-10,2",
];
function save(name, text, type) {
  const a = el("a");
  a.href = URL.createObjectURL(
    new Blob([text], {
      type,
    }),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
const controls = ["fa", "fb", "fo", "fc"];
const names = ["A", "B", "Outcome", "Check"];
function num(s) {
  return typeof s === "string" &&
    /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(s) &&
    Number.isFinite(+s)
    ? +s
    : null;
}
const sheetHeader = "event_id,event_date,a_low,a_mid,a_high,b_low,b_mid,b_high,actual";
const sheetSample = [
  sheetHeader,
  "order-01,2026-01-06,60%,30%,10%,20%,50%,30%,-1",
  "order-02,2026-01-07,0.25,0.5,0.25,0.1,0.7,0.2,0",
  "order-03,2026-01-08,0.2,0.2,0.6,,,,1",
  "order-04,2026-01-09,0.2,0.6,0.2,0.1,0.7,0.2,",
].join("\n");
put("sheetHeader", sheetHeader);
function csv(text, idx, header = fields[idx], separator = ",") {
  const fail = (msg) => {
    throw Error((names[idx] || "Table") + ": " + msg);
  };
  const raw = text.replace(/^\uFEFF/, "").split(/\r\n?|\n/);
  const records = [];
  for (let j = 0; j < raw.length; j++) {
    if (!raw[j].length) continue;
    const cells = [];
    let v = "",
      quoted = false,
      ended = false;
    for (let i = 0; i < raw[j].length; i++) {
      const c = raw[j][i];
      if (quoted) {
        if (c !== '"') v += c;
        else if (raw[j][i + 1] === '"') {
          i++;
          v += '"';
        } else {
          quoted = false;
          ended = true;
        }
      } else if (c === separator) {
        cells.push(v);
        v = "";
        ended = false;
      } else if (c === '"' && !v && !ended) {
        quoted = true;
      } else if (c === '"' || ended) fail("Malformed quotes on line " + (j + 1));
      else v += c;
    }
    if (quoted) fail("Multiline fields are not supported. Line " + (j + 1));
    cells.push(v);
    if (
      !records.length &&
      (cells.join(",") !== header || cells.length !== header.split(",").length)
    )
      fail("Expected header " + header);
    cells.line = j + 1;
    records.push(cells);
  }
  if (!records.length) fail("Missing header");
  return records.slice(1);
}
function table(records, idx) {
  const map = new Map();
  records.forEach((line, i) => {
    const [id, date, ...values] = line,
      n = line.line ?? i + 2;
    const fail = (msg) => {
      throw Error(names[idx] + " line " + n + " · " + msg);
    };
    if (!id || id.trim() !== id || [...id].length > 120 || /[\p{C}\p{Zl}\p{Zp}\u00a0]/u.test(id))
      fail("Use a trimmed, printable ID (1–120 characters).");
    if (values.length !== (idx >= 2 ? 1 : 3)) fail("Wrong column count");
    const dateOK =
      /^\d{4}-\d{2}-\d{2}$/.test(date) &&
      !date.startsWith("0000") &&
      Number.isFinite(Date.parse(date)) &&
      new Date(date).toISOString().slice(0, 10) === date;
    const p = values.map((value) => {
      if (line.sheet && idx < 2 && value.endsWith("%")) {
        const percent = num(value.slice(0, -1));
        return percent === null ? null : percent / 100;
      }
      return num(value);
    });
    const bad = p.some((x) => x == null);
    const sum = bad ? null : p.reduce((a, b) => a + b, 0);
    const gap = sum == null ? null : Math.abs(sum - 1);
    const kind =
      idx >= 2
        ? bad
          ? "invalid"
          : "actual"
        : bad || p.some((x) => x < 0 || x > 1)
          ? "invalid"
          : gap <= 1e-12
            ? "exact"
            : gap <= 0.000150000001 &&
                p.every((x) => Math.abs(x * 10000 - Math.round(x * 10000)) <= 1e-9)
              ? "round"
              : "invalid";
    const record = {
      id,
      line: n,
      date,
      dateOK,
      raw: values,
      p,
      sum,
      kind,
    };
    if (map.has(id)) {
      const prior = map.get(id);
      if (!prior.duplicates) prior.duplicates = [];
      prior.duplicates.push(record);
    } else map.set(id, record);
  });
  return map;
}
let sheetMode = false;
let tables,
  lo,
  hi,
  custom,
  strict = false,
  exactDate = false,
  rows = [],
  chosen = null,
  page = 0,
  ok = [];
const levels = () => (custom ? ["Low", "Middle", "High"] : ["Away", "Draw", "Home"]);
function load(records, l, h, user, fromSheet = false) {
  if (l === null || h === null || l >= h)
    throw Error("Low and high cutoffs must be finite, with low < high.");
  const checked = records.map(table);
  sheetMode = fromSheet;
  tables = checked;
  showInput(null);
  lo = l;
  hi = h;
  custom = user;
  strict = user;
  exactDate = false;
  chosen = null;
  $("credit").hidden = user;
  $("filter").value = "all";
  $("search").value = "";
  $("files").hidden = true;
  put("error", "");
  refresh();
}
function calc(rec, y) {
  if (!rec || y == null || rec.kind === "invalid" || (rec.kind === "round" && strict)) return null;
  const p = rec.p.map((v) => (rec.kind === "round" ? v / rec.sum : v));
  const top = p.indexOf(Math.max(...p));
  return {
    p,
    top: p.filter((v) => v === p[top]).length === 1 ? top : null,
    rps: ((p[0] - Number(y === 0)) ** 2 + (p[2] - Number(y === 2)) ** 2) / 2,
    brier: p.reduce((a, v, i) => a + (v - Number(i === y)) ** 2, 0) / 3,
  };
}
function compare(id) {
  const input = tables.map((m) => m.get(id));
  const [a, b, o, c] = input;
  const tags = [];
  let valid = true;
  const changed = new Set(input.filter((x) => x && !x.duplicates).map((x) => x.date)).size > 1;
  const hasRound = [a, b].some((x) => x?.kind === "round");
  input.forEach((r, i) => {
    const prefix = names[i] + " ";
    if (!r) {
      tags.push(prefix + "missing");
      valid = false;
      return;
    }
    if (r.duplicates) {
      tags.push(prefix + "duplicate lines " + [r, ...r.duplicates].map((q) => q.line).join("/"));
      valid = false;
      return;
    }
    if (!r.dateOK) {
      tags.push(prefix + "bad date");
      valid = false;
    }
    if (r.kind === "invalid") {
      tags.push(prefix + "invalid value");
      valid = false;
    }
    if (r.kind === "round") tags.push(prefix + (strict ? "sum excluded" : "rescaled"));
  });
  if (changed) tags.push("different dates");
  const conflict =
    c?.kind === "actual" &&
    o?.kind === "actual" &&
    !c.duplicates &&
    !o.duplicates &&
    c.p[0] !== o.p[0];
  if (conflict) tags.push("conflicting outcomes");
  const v = o?.p[0],
    idx = v == null ? null : v <= lo ? 0 : v >= hi ? 2 : 1;
  const A = valid && !conflict ? calc(a, idx) : null,
    B = valid && !conflict ? calc(b, idx) : null;
  const paired = !!A && !!B && (!changed || !exactDate);
  const flip = paired && A.top !== null && B.top !== null && A.top !== B.top;
  if (flip) tags.push("new favorite");
  return {
    id,
    a,
    b,
    o,
    c,
    idx,
    changed,
    hasRound,
    paired,
    conflict,
    A,
    B,
    flip,
    tags,
    delta: paired ? B.rps - A.rps : null,
  };
}
const filters = {
  all: "All",
  ok: "Paired",
  excluded: "Excluded",
  conflict: "Conflicts",
  date: "Date changes",
  round: "Rounding",
  flip: "New favorite",
  better: "B lower",
  worse: "A lower",
};
for (const key of Object.keys(filters)) $("filter").add(new Option(key, key));
const is = (r, k) =>
  ({
    all: true,
    ok: r.paired,
    excluded: !r.paired,
    conflict: r.conflict,
    date: r.changed,
    round: r.hasRound,
    flip: r.flip,
    better: r.delta < -1e-12,
    worse: r.delta > 1e-12,
  })[k];
function tile(label, value, note) {
  const div = el("div", "", "tile");
  div.append(el("span", label), el("strong", value), el("small", note));
  $("kpis").append(div);
}
function refresh() {
  rows = Array.from(new Set(tables.flatMap((m) => Array.from(m.keys()))), compare);
  ok = rows.filter((r) => r.paired);
  page = 0;
  const n = ok.length,
    total = rows.length;
  const sum = (k) => rows.filter((r) => is(r, k)).length;
  const nb = sum("better"),
    na = sum("worse"),
    tie = n - nb - na;
  const ra = mean(ok, (r) => r.A.rps),
    rb = mean(ok, (r) => r.B.rps),
    diff = n ? rb - ra : null;
  const sa = mean(ok, (r) => r.A.brier),
    sb = mean(ok, (r) => r.B.brier);
  const withStrict = ok.filter((r) => !r.hasRound).length;
  const over = rows.filter((r) => r.A && r.B && r.changed).length;
  put(
    "headline",
    custom
      ? "Which events are comparable?"
      : "How many of 380 matches disappear if dates must match?",
  );
  put(
    "source",
    custom
      ? sheetMode
        ? "Pasted table · Two forecasts per event. Blank forecasts and missing outcomes stay out of both means."
        : "Two snapshots, evaluated against common outcomes."
      : "Premier League 2022/23 · A is an early snapshot. B is a later archive. Actual = home goals minus away goals.",
  );
  for (const [id, v] of Object.entries({
    key: !exactDate,
    date: exactDate,
    strict,
    tolerant: !strict,
  }))
    $(id).setAttribute("aria-pressed", v);
  put(
    "method",
    (exactDate ? "Match ID and event date. " : "Pair by ID and flag date changes. ") +
      (strict
        ? "Reject sums more than 10⁻¹² from 1. "
        : "Rescale 4-decimal probabilities only if the sum differs from 1 by at most 0.00015. Originals retained. ") +
      "Low ≤ " +
      lo +
      ", high ≥ " +
      hi +
      ".",
  );
  $("kpis").replaceChildren();
  tile("Paired events", n + " / " + total, "Of all distinct event IDs");
  tile("Date changes", sum("date"), over + " otherwise eligible");
  tile("Rounding flags", sum("round"), withStrict + " pairs under strict sums");
  tile("New favorite", sum("flip"), "Paired, no ties at the top");
  put("n1", "B lower " + nb);
  put("n2", "A lower " + na);
  put("n3", "Tied " + tie);
  $("bar").replaceChildren(
    ...[nb, na, tie].map((v) => {
      const i = el("i");
      i.style.width = (n ? (100 * v) / n : 0) + "%";
      return i;
    }),
  );
  $("sums").replaceChildren(
    ...[
      "Mean",
      "A",
      "B",
      "Δ B − A",
      "RPS",
      mark(ra),
      mark(rb),
      sign(diff),
      "Brier",
      mark(sa),
      mark(sb),
      sign(n ? sb - sa : null),
    ].map((x) => el("span", x)),
  );
  put(
    "summary",
    n
      ? (n < 200 ? "INSUFFICIENT DATA · Inspect only. " : "") +
          (custom
            ? "Confirm IDs refer to the same event. Brier is averaged over the three categories."
            : "Try ID + date. The change in sample can shift both scores. These snapshots contain different information.")
      : "No eligible pairs. Check IDs, sums and outcome coverage.",
  );
  for (const opt of $("filter").options)
    opt.text = filters[opt.value] + " (" + sum(opt.value) + ")";
  rows.sort((a, b) => Number(b.paired) - Number(a.paired) || Math.abs(b.delta) - Math.abs(a.delta));
  draw(true);
}
function detail(r) {
  if (!r) {
    put("which", "No results");
    for (const i of ["matrix", "when", "obs", "why"]) put(i, "");
    return;
  }
  const level = levels();
  put("which", r.id);
  put(
    "obs",
    r.conflict
      ? "Conflict " + r.o.raw[0] + " / " + r.c.raw[0]
      : r.o?.duplicates
        ? "Duplicate outcome"
        : r.idx == null
          ? "Unknown"
          : "Actual " + r.o.raw[0] + " · " + level[r.idx],
  );
  put(
    "when",
    "A " + (r.a?.date || "—") + "　B " + (r.b?.date || "—") + "　Observed " + (r.o?.date || "—"),
  );
  const matrix = $("matrix");
  matrix.replaceChildren();
  for (const [i, v] of ["Raw", ...level, "Sum"].entries())
    matrix.append(
      el("div", v, "head" + (i === r.idx + 1 && r.idx !== null && !r.conflict ? " chosen" : "")),
    );
  for (const [k, x] of [
    ["A", r.a],
    ["B", r.b],
  ]) {
    [k, ...(x?.raw ?? ["—", "—", "—"]), mark(x?.sum)].forEach((v, j) =>
      matrix.append(el("div", v, j === r.idx + 1 && r.idx !== null && !r.conflict ? "chosen" : "")),
    );
  }
  put(
    "why",
    (r.paired
      ? "RPS " + mark(r.A.rps) + " → " + mark(r.B.rps) + " · Δ " + sign(r.delta) + " · "
      : "Excluded · ") + (r.tags.join(" · ") || "No flags"),
  );
}
function draw(reset) {
  const q = $("search").value.trim().toLowerCase();
  const list = rows.filter((r) => is(r, $("filter").value) && r.id.toLowerCase().includes(q)),
    start = page * 10;
  const subset = list.slice(start, start + 10);
  if (reset && !subset.some((r) => r.id === chosen)) chosen = subset[0]?.id;
  detail(subset.find((r) => r.id === chosen));
  $("lines").replaceChildren();
  for (const r of subset) {
    const tr = el("tr", "", chosen === r.id ? "on" : "");
    const td = el("td"),
      btn = el("button", r.id);
    btn.onclick = () => {
      chosen = r.id;
      draw(false);
      $("detail").focus({
        preventScroll: true,
      });
      $("detail").scrollIntoView({
        block: "center",
      });
    };
    td.append(btn);
    tr.append(td);
    [
      r.a?.date,
      r.b?.date,
      r.o?.date,
      r.conflict ? r.o.raw[0] + " / " + r.c.raw[0] : r.o?.raw[0],
      mark(r.paired ? r.A.rps : null),
      mark(r.paired ? r.B.rps : null),
      sign(r.delta),
      r.tags.join(" · ") || "—",
    ].forEach((v, i) => tr.append(el("td", v ?? "—", i === 6 && r.delta > 0 ? "warm" : "")));
    $("lines").append(tr);
  }
  $("prev").disabled = page === 0;
  $("next").disabled = start + 10 >= list.length;
  put(
    "count",
    list.length
      ? start + 1 + " – " + Math.min(start + 10, list.length) + " / " + list.length
      : "No matching rows",
  );
}
function setupTemplates() {
  document.title = "ScenarioMark · Compare forecasts";
  $("search").placeholder = "Search ID";
  $("templates").replaceChildren();
  ["A", "B", "outcome"].forEach((k, i) => {
    const btn = el("button", "Download " + k + " template");
    btn.onclick = () =>
      save(
        "template-" + names[i] + ".csv",
        "\uFEFF" + fields[i] + "\n" + example[i] + "\n",
        "text/csv;charset=utf-8",
      );
    $("templates").append(btn);
  });
}
function showInput(which) {
  $("files").hidden = which !== "files";
  $("sheet").hidden = which !== "sheet";
  $("sheetBtn").setAttribute("aria-expanded", String(which === "sheet"));
  $("open").setAttribute("aria-expanded", String(which === "files"));
  if (which === "sheet") $("sheetText").focus({ preventScroll: true });
}
function parseSheet(text) {
  if (new Blob([text]).size > 5000000) throw Error("5 MB per table limit.");
  const separator = text.split(/\r?\n/, 1)[0].includes("\t") ? "\t" : ",";
  const parsed = csv(text, 4, sheetHeader, separator);
  if (!parsed.length) throw Error("Paste at least one event below the header.");
  const out = [[], [], []],
    ids = new Set();
  for (const row of parsed) {
    const [id, date, ...values] = row;
    if (row.length !== 9) throw Error("Line " + row.line + " needs 9 columns, including blanks.");
    if (ids.has(id)) throw Error("Repeated ID on line " + row.line + ". Keep one row per event.");
    ids.add(id);
    if (values.every((v) => v === "")) throw Error("No values on line " + row.line + ".");
    for (const [i, raw] of [values.slice(0, 3), values.slice(3, 6), values.slice(6)].entries()) {
      if (raw.every((v) => v === "")) continue;
      const entry = [id, date, ...raw];
      entry.line = row.line;
      entry.sheet = true;
      out[i].push(entry);
    }
  }
  return out;
}
$("open").onclick = () => showInput($("files").hidden ? "files" : null);
$("sheetBtn").onclick = () => showInput($("sheet").hidden ? "sheet" : null);
$("exampleSheet").onclick = () => {
  $("sheetText").value = sheetSample.replaceAll(",", "\t");
  $("sLo").value = "-1";
  $("sHi").value = "1";
  put("sheetError", "");
};
$("clearSheet").onclick = () => {
  $("sheetText").value = "";
  put("sheetError", "");
};
$("runSheet").onclick = () => {
  try {
    const input = parseSheet($("sheetText").value);
    load(input, num($("sLo").value), num($("sHi").value), true, true);
    put("sheetError", "");
  } catch (e) {
    put("sheetError", e.message + " Previous comparison retained.");
  }
};
$("restore").onclick = () => {
  load(source, -1, 1, false);
  for (const id of controls) $(id).value = "";
  $("sheetText").value = "";
  put("sheetError", "");
  for (const id of ["lo", "sLo"]) $(id).value = "-1";
  for (const id of ["hi", "sHi"]) $(id).value = "1";
};
$("go").onclick = async () => {
  $("go").disabled = true;
  try {
    const inputs = controls.map((id) => $(id).files[0]);
    if (!inputs[3]) inputs.pop();
    if (!inputs.every(Boolean)) throw Error("Choose A, B and outcome files.");
    if (inputs.some((f) => f.size > 5000000)) throw Error("5 MB per file limit.");
    const text = await Promise.all(
      inputs.map(async (f) =>
        new TextDecoder("utf-8", {
          fatal: true,
        }).decode(await f.arrayBuffer()),
      ),
    );
    load(
      text.map((body, idx) => csv(body, idx)),
      num($("lo").value),
      num($("hi").value),
      true,
    );
  } catch (e) {
    put("error", e.message + " Previous comparison retained.");
  } finally {
    $("go").disabled = false;
  }
};
$("key").onclick = () => {
  exactDate = false;
  refresh();
};
$("date").onclick = () => {
  exactDate = true;
  refresh();
};
$("strict").onclick = () => {
  strict = true;
  refresh();
};
$("tolerant").onclick = () => {
  strict = false;
  refresh();
};
$("prev").onclick = () => {
  page--;
  draw(true);
};
$("next").onclick = () => {
  page++;
  draw(true);
};
$("search").oninput = $("filter").onchange = () => {
  page = 0;
  draw(true);
};
$("export").onclick = () =>
  save(
    "paired-audit.json",
    JSON.stringify(
      {
        schema: "scenariomark.browser.v1",
        demo: !custom,
        format: sheetMode ? "table" : "snapshots",
        strict,
        require_same_date: exactDate,
        low_inclusive: lo,
        high_inclusive: hi,
        rows,
      },
      null,
      2,
    ),
    "application/json",
  );
setupTemplates();
load(source, -1, 1, false);
if (location.hash === "#paste") showInput("sheet");
