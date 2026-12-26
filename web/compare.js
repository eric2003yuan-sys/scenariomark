"use strict";
const $ = (id) => document.getElementById(id);
const put = (id, v) => {
  $(id).textContent = v;
};
let zh = location.hash === "#zh";
const t = (en, cn) => (zh ? cn : en);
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
  a.href = URL.createObjectURL(new Blob([text], { type }));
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
function csv(text, idx) {
  const fail = (msg) => {
    throw Error(names[idx] + ": " + msg);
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
      } else if (c === ",") {
        cells.push(v);
        v = "";
        ended = false;
      } else if (c === '"' && !v && !ended) {
        quoted = true;
      } else if (c === '"' || ended)
        fail(t("Malformed quotes on line ", "引号格式有误，行号 ") + (j + 1));
      else v += c;
    }
    if (quoted)
      fail(t("Multiline fields are not supported. Line ", "引号未闭合或跨行，行号 ") + (j + 1));
    cells.push(v);
    if (
      !records.length &&
      (cells.join(",") !== fields[idx] || cells.length !== fields[idx].split(",").length)
    )
      fail(t("Expected header ", "表头应为 ") + fields[idx]);
    cells.line = j + 1;
    records.push(cells);
  }
  if (!records.length) fail(t("Missing header", "缺少表头"));
  return records.slice(1);
}
function table(records, idx) {
  const map = new Map();
  records.forEach((line, i) => {
    const [id, date, ...values] = line,
      n = line.line ?? i + 2;
    const fail = (msg) => {
      throw Error(names[idx] + t(" line ", " 行 ") + n + " · " + msg);
    };
    if (!id || id.trim() !== id || [...id].length > 120 || /[\p{C}\p{Zl}\p{Zp}\u00a0]/u.test(id))
      fail(
        t(
          "Use a trimmed, printable ID (1–120 characters).",
          "请使用无首尾空格的 1 至 120 个可打印字符作为 ID。",
        ),
      );
    if (values.length !== (idx >= 2 ? 1 : 3)) fail(t("Wrong column count", "列数与模板不符"));
    const dateOK =
      /^\d{4}-\d{2}-\d{2}$/.test(date) &&
      !date.startsWith("0000") &&
      Number.isFinite(Date.parse(date)) &&
      new Date(date).toISOString().slice(0, 10) === date;
    const p = values.map(num);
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
    const record = { id, line: n, date, dateOK, raw: values, p, sum, kind };
    if (map.has(id)) {
      const prior = map.get(id);
      if (!prior.duplicates) prior.duplicates = [];
      prior.duplicates.push(record);
    } else map.set(id, record);
  });
  return map;
}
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
const levels = () =>
  custom
    ? t(["Low", "Middle", "High"], ["低位", "中位", "高位"])
    : t(["Away", "Draw", "Home"], ["客胜", "平局", "主胜"]);
function load(records, l, h, user) {
  if (l === null || h === null || l >= h)
    throw Error(
      t("Low and high cutoffs must be finite, with low < high.", "低位上限必须小于高位下限。"),
    );
  const checked = records.map(table);
  tables = checked;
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
      tags.push(prefix + t("missing", "缺失"));
      valid = false;
      return;
    }
    if (r.duplicates) {
      tags.push(
        prefix +
          t("duplicate lines ", "重复行 ") +
          [r, ...r.duplicates].map((q) => q.line).join("/"),
      );
      valid = false;
      return;
    }
    if (!r.dateOK) {
      tags.push(prefix + t("bad date", "日期无效"));
      valid = false;
    }
    if (r.kind === "invalid") {
      tags.push(prefix + t("invalid value", "数值无效"));
      valid = false;
    }
    if (r.kind === "round")
      tags.push(prefix + (strict ? t("sum excluded", "尾差排除") : t("rescaled", "尾差校正")));
  });
  if (changed) tags.push(t("different dates", "日期不同"));
  const conflict =
    c?.kind === "actual" &&
    o?.kind === "actual" &&
    !c.duplicates &&
    !o.duplicates &&
    c.p[0] !== o.p[0];
  if (conflict) tags.push(t("conflicting outcomes", "结果冲突"));
  const v = o?.p[0],
    idx = v == null ? null : v <= lo ? 0 : v >= hi ? 2 : 1;
  const A = valid && !conflict ? calc(a, idx) : null,
    B = valid && !conflict ? calc(b, idx) : null;
  const paired = !!A && !!B && (!changed || !exactDate);
  const flip = paired && A.top !== null && B.top !== null && A.top !== B.top;
  if (flip) tags.push(t("new favorite", "首选变化"));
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
  all: ["All", "全部"],
  ok: ["Paired", "已比较"],
  excluded: ["Excluded", "未比较"],
  conflict: ["Conflicts", "结果冲突"],
  date: ["Date changes", "日期不同"],
  round: ["Rounding", "存在尾差"],
  flip: ["New favorite", "首选变化"],
  better: ["B lower", "B 误差更小"],
  worse: ["A lower", "A 误差更小"],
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
      ? t("Which events are comparable?", "两版预测，哪些事件可以公平比较？")
      : t(
          "How many of 380 matches disappear if dates must match?",
          "380 场比赛，用日期匹配会漏掉多少场？",
        ),
  );
  put(
    "source",
    custom
      ? t("Two snapshots, evaluated against common outcomes.", "自有数据 · 两版按同一组结果核对。")
      : t(
          "Premier League 2022/23 · A is an early snapshot. B is a later archive. Actual = home goals minus away goals.",
          "2022/23 英超 · A 为赛季前留存，B 为后期归档。按主队净胜球分为客胜、平局和主胜。",
        ),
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
    (exactDate
      ? t("Match ID and event date. ", "ID 和事件日期必须相同。")
      : t("Pair by ID and flag date changes. ", "以 ID 对齐，日期不同会标记。")) +
      (strict
        ? t("Reject sums more than 10⁻¹² from 1. ", "合计偏差大于 10⁻¹² 的记录不计分。")
        : t(
            "Rescale 4-decimal probabilities only if the sum differs from 1 by at most 0.00015. Originals retained. ",
            "仅对最多四位小数且合计误差不超过 0.00015 的组合按比例调平，保留原值。",
          )) +
      t("Low ≤ ", "低位 ≤ ") +
      lo +
      t(", high ≥ ", "，高位 ≥ ") +
      hi +
      ".",
  );
  $("kpis").replaceChildren();
  tile(
    t("Paired events", "共同可比事件"),
    n + " / " + total,
    t("Of all distinct event IDs", "以全部事件 ID 的并集为分母"),
  );
  tile(
    t("Date changes", "日期差异"),
    sum("date"),
    t(over + " otherwise eligible", over + " 条仅因日期匹配会漏掉"),
  );
  tile(
    t("Rounding flags", "存在尾差"),
    sum("round"),
    t(withStrict + " pairs under strict sums", "严格校验可比 " + withStrict + " 条"),
  );
  tile(
    t("New favorite", "最高概率项变化"),
    sum("flip"),
    t("Paired, no ties at the top", "仅统计可比且无并列的事件"),
  );
  put("n1", t("B lower ", "B 更低 ") + nb);
  put("n2", t("A lower ", "A 更低 ") + na);
  put("n3", t("Tied ", "相同 ") + tie);
  $("bar").replaceChildren(
    ...[nb, na, tie].map((v) => {
      const i = el("i");
      i.style.width = (n ? (100 * v) / n : 0) + "%";
      return i;
    }),
  );
  $("sums").replaceChildren(
    ...[
      t("Mean", "均值"),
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
      ? (n < 200 ? t("INSUFFICIENT DATA · Inspect only. ", "样本不足，仅供核对。") : "") +
          (custom
            ? t(
                "Confirm IDs refer to the same event. Brier is averaged over the three categories.",
                "请确认相同 ID 对应相同事件。Brier 为每类平均口径。",
              )
            : t(
                "Try ID + date. The change in sample can shift both scores. These snapshots contain different information.",
                "切换到日期匹配，观察样本和分数怎样变化。两份存档的信息时点不同。",
              ))
      : t(
          "No eligible pairs. Check IDs, sums and outcome coverage.",
          "暂无共同可比样本。请检查 ID、日期、概率合计与结果。",
        ),
  );
  for (const opt of $("filter").options)
    opt.text = t(...filters[opt.value]) + " (" + sum(opt.value) + ")";
  rows.sort((a, b) => Number(b.paired) - Number(a.paired) || Math.abs(b.delta) - Math.abs(a.delta));
  draw(true);
}
function detail(r) {
  if (!r) {
    put("which", t("No results", "没有匹配事件"));
    for (const i of ["matrix", "when", "obs", "why"]) put(i, "");
    return;
  }
  const level = levels();
  put("which", r.id);
  put(
    "obs",
    r.conflict
      ? t("Conflict ", "冲突 ") + r.o.raw[0] + " / " + r.c.raw[0]
      : r.o?.duplicates
        ? t("Duplicate outcome", "重复结果")
        : r.idx == null
          ? t("Unknown", "未知")
          : t("Actual ", "实际 ") + r.o.raw[0] + " · " + level[r.idx],
  );
  put(
    "when",
    "A " +
      (r.a?.date || "—") +
      "　B " +
      (r.b?.date || "—") +
      t("　Observed ", "　实际 ") +
      (r.o?.date || "—"),
  );
  const matrix = $("matrix");
  matrix.replaceChildren();
  for (const [i, v] of [t("Raw", "原值"), ...level, t("Sum", "合计")].entries())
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
      : t("Excluded · ", "未比较 · ")) + (r.tags.join(" · ") || t("No flags", "无异常标记")),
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
      $("detail").focus({ preventScroll: true });
      $("detail").scrollIntoView({ block: "center" });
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
      : t("No matching rows", "没有符合条件的记录"),
  );
}
function localize() {
  document.documentElement.lang = zh ? "zh-CN" : "en";
  document.title = t("ScenarioMark · Compare forecasts", "ScenarioMark · 两版预测对照");
  document.querySelectorAll("[data-cn]").forEach((n) => {
    if (!n.dataset.en) n.dataset.en = n.textContent;
    n.textContent = t(n.dataset.en, n.dataset.cn);
  });
  put("lang", t("中文", "English"));
  $("caseLink").hash = zh ? "zh" : "";
  $("search").placeholder = t("Search ID", "搜索 ID");
  $("templates").replaceChildren();
  ["A", "B", t("outcome", "结果")].forEach((k, i) => {
    const btn = el("button", t("Download " + k + " template", "下载" + k + "模板"));
    btn.onclick = () =>
      save(
        "template-" + names[i] + ".csv",
        "\uFEFF" + fields[i] + "\n" + example[i] + "\n",
        "text/csv;charset=utf-8",
      );
    $("templates").append(btn);
  });
}
$("open").onclick = () => {
  $("files").hidden = !$("files").hidden;
};
$("restore").onclick = () => {
  load(source, -1, 1, false);
  for (const id of controls) $(id).value = "";
};
$("go").onclick = async () => {
  $("go").disabled = true;
  try {
    const inputs = controls.map((id) => $(id).files[0]);
    if (!inputs[3]) inputs.pop();
    if (!inputs.every(Boolean))
      throw Error(t("Choose A, B and outcome files.", "请选择 A、B 和实际结果文件。"));
    if (inputs.some((f) => f.size > 5000000))
      throw Error(t("5 MB per file limit.", "单文件上限为 5 MB。"));
    const text = await Promise.all(
      inputs.map(async (f) =>
        new TextDecoder("utf-8", { fatal: true }).decode(await f.arrayBuffer()),
      ),
    );
    load(text.map(csv), num($("lo").value), num($("hi").value), true);
  } catch (e) {
    put("error", e.message + t(" Previous comparison retained.", "  下方仍是上一次的结果。"));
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
$("lang").onclick = () => {
  location.hash = zh ? "en" : "zh";
};
window.addEventListener("hashchange", () => {
  zh = location.hash === "#zh";
  localize();
  refresh();
});
localize();
load(source, -1, 1, false);
