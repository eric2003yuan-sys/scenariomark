"use strict";
const {
  result: data,
  alternatives,
  demo,
  lang,
} = JSON.parse(document.getElementById("payload").textContent);
const { summary: s, rows, pending, drift: d } = data;
const $ = (id) => document.getElementById(id);
const put = (id, value) => {
  $(id).textContent = value;
};
let zh = lang === "zh",
  selected = rows.length - 1,
  value = rows[selected]?.actual,
  page = 0;
const t = (cn, en) => (zh ? cn : en);
const num = (x, places = 4) => (x == null ? "—" : x.toFixed(places));
const signed = (x) => (x == null ? "—" : (x > 0 ? "+" : "") + num(x));
const pct = (x, places = 1) => num(100 * x, places) + "%";
const points = (x) => (x == null ? "—" : num(100 * x, 2) + t(" 个百分点", " pp"));
const unit = (x) => x + (demo ? t(" 小时", " h") : "");
const date = (x) => x.slice(0, 10);
const stamp = (x) =>
  x
    .replace("T", " ")
    .replace(/(\.\d*?)0+Z$/, "$1Z")
    .replace(".Z", "Z");
const node = (tag, text = "", cls = "") => {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = cls;
  return el;
};
function options(id, values, active, name) {
  $(id).replaceChildren(...values.map(([key, label]) => new Option(label, key)));
  $(id).value = active;
  $(id).setAttribute("aria-label", name);
}
function metric(title, number, note, cls = "") {
  const item = node("div", "", "metric");
  item.append(node("label", title), node("strong", number, cls), node("small", note));
  $("metrics").append(item);
}
function overview() {
  document.documentElement.lang = zh ? "zh-CN" : "en";
  const kind = demo ? t("模拟数据", "Synthetic data") : t("本地报告", "Offline report");
  put("kind", kind);
  put("lang", t("English", "中文"));
  put("export", t("导出 JSON", "Save JSON"));
  const title = demo
    ? t("交付时间预测复盘", "Delivery forecast audit")
    : t("情景预测复盘", "Scenario forecast audit");
  put("title", title);
  document.title = title + " · ScenarioMark";
  put(
    "description",
    (demo
      ? t(
          "模拟配送记录，负数表示提前，正数表示延迟。",
          "Synthetic deliveries. Negative hours are early, positive hours late. ",
        )
      : "") +
      t(
        "已结算 " + s.resolved + " 条，待结算 " + s.pending + " 条。分数越低越好。",
        "Resolved " + s.resolved + " · Pending " + s.pending + " · Lower scores are better.",
      ),
  );
  put(
    "dates",
    data.as_of
      ? t("截至 ", "As of ") + stamp(data.as_of)
      : rows.length
        ? t("结算期 · UTC", "Resolutions · UTC") +
          "\n" +
          date(rows[0].resolved_at) +
          " — " +
          date(rows.at(-1).resolved_at)
        : "",
  );
  $("warning").hidden = s.sample_status !== "INSUFFICIENT DATA";
  put(
    "warning",
    t(
      "样本不足 200 条，分数仅供核对，不能据此判断预测能力。",
      "Fewer than 200 resolutions. Use these scores for inspection only.",
    ) + " · INSUFFICIENT DATA",
  );
  $("metrics").replaceChildren();
  const baseline = t("等概率基准 ", "Uniform baseline ");
  metric(t("布里尔分数 · Brier", "Mean Brier"), num(s.brier), baseline + num(s.uniform_brier));
  metric(t("排序概率分数 · RPS", "Normalized RPS"), num(s.rps), baseline + num(s.uniform_rps));
  metric(
    t("校准误差 · ECE", "Calibration error (ECE)"),
    s.ece === null ? "—" : pct(s.ece, 2),
    t(
      "共 " + data.calibration.count + " 个情景，分 " + data.bin_count + " 档",
      data.calibration.count + " scenarios · " + data.bin_count + " bins",
    ),
  );
  metric(
    t("近期 Brier 变化", "Recent Brier change"),
    signed(d.delta),
    d.delta === null
      ? t("需至少 " + 2 * d.window + " 条记录", "Requires " + 2 * d.window + " resolutions")
      : t("最近 " + d.window + " 条与此前对比", "Last " + d.window + " vs. earlier"),
    d.delta > 0 ? "bad" : d.delta < 0 ? "good" : "",
  );
  $("explorer").hidden = $("charts").hidden = !rows.length;
  put(
    "foot",
    t(
      "Brier 和 RPS 越低越好。等概率基准给每个情景 1/3 的概率。分数采用已结算记录的平均值，结果仅作描述。报告和导出的 JSON 均含逐条数据，分享前请检查。",
      "Lower Brier and RPS are better. The uniform reference assigns 1/3 to each scenario. Scores average resolved forecasts and are descriptive. Both this file and the JSON export contain individual records.",
    ),
  );
}
function selectRow(index, jump = false) {
  selected = index;
  value = rows[index].actual;
  $("choose").value = String(index);
  showCase();
  ledger();
  if (jump) {
    $("explorer").scrollIntoView({ block: "center" });
    $("slider").focus({ preventScroll: true });
  }
}
function bounds() {
  const row = rows[selected],
    [lo, , hi] = row.scenarios.map((x) => x.target);
  const min = Math.min(lo, row.actual),
    max = Math.max(hi, row.actual);
  const scale = Math.max(Math.abs(min), Math.abs(max));
  const gap = Math.max((max / scale - min / scale) * 0.18, 1e-12);
  return [
    Math.max(-Number.MAX_VALUE, (min / scale - gap) * scale),
    Math.min(Number.MAX_VALUE, (max / scale + gap) * scale),
    scale,
  ];
}
function showCase() {
  const row = rows[selected],
    [a, b, c] = row.scenarios;
  const [min, max, scale] = bounds();
  const pos = (x) => (100 * (x / scale - min / scale)) / (max / scale - min / scale);
  const index = value <= a.target ? 0 : value >= c.target ? 2 : 1;
  const result = alternatives[selected][index];
  const original = value === row.actual;
  put("caseHeading", t("单条预测复盘", "Replay a forecast"));
  put(
    "instructions",
    t(
      "拖动滑块或点击下方区间，查看情景和分数怎样变化。汇总数据保持不变。",
      "Move the slider or select a range. Only this example changes.",
    ),
  );
  put("probTitle", t("预测时给出的概率", "Forecast probabilities"));
  put("mode", original ? t("实际结果", "Observed") : t("假设结果", "What if"));
  put("reset", t("还原实际值", "Reset"));
  $("reset").disabled = original;
  const label =
    demo && value !== 0
      ? (value < 0 ? t("提前 ", "Early by ") : t("延迟 ", "Late by ")) + unit(Math.abs(value))
      : demo
        ? t("准时送达", "On time")
        : t("观测值 ", "Value ") + unit(value);
  put("actual", label);
  const slider = $("slider");
  slider.setAttribute("aria-label", t("模拟观测结果", "Simulate outcome"));
  slider.setAttribute("aria-valuetext", label);
  slider.value = String(Math.round(pos(value) * 10));
  const l = pos(a.target) + "%",
    r = pos(c.target) + "%";
  slider.style.background =
    "linear-gradient(90deg,#269583 0 " + l + ",#bedbd5 " + l + " " + r + ",#e7b08a " + r + " 100%)";
  const intervals = [
    "≤ " + unit(a.target),
    a.target + " < x < " + unit(c.target),
    "≥ " + unit(c.target),
  ];
  $("choices").replaceChildren();
  $("bars").replaceChildren();
  row.scenarios.forEach((item, i) => {
    const btn = node("button", item.label + "  ·  " + intervals[i], i === index ? "active" : "");
    btn.setAttribute("aria-pressed", String(i === index));
    btn.onclick = () => {
      value = item.target;
      showCase();
      $("choices").children[i].focus({ preventScroll: true });
    };
    $("choices").append(btn);
    const bar = node("div", "", "bar" + (i === index ? " win" : ""));
    const caption = node("span", item.label);
    caption.title = item.label;
    const rail = node("i"),
      fill = node("b");
    fill.style.width = pct(item.probability, 4);
    rail.append(fill);
    bar.append(caption, rail, node("span", Number((item.probability * 100).toFixed(2)) + "%"));
    $("bars").append(bar);
  });
  const low = a.target,
    high = c.target;
  if (demo) {
    put(
      "rule",
      t(
        "提前至少 " +
          -low +
          " 小时算 " +
          a.label +
          "，延迟至少 " +
          high +
          " 小时算 " +
          c.label +
          "，其余算 " +
          b.label +
          "。",
        "At least " +
          -low +
          " h early counts as " +
          a.label +
          ". At least " +
          high +
          " h late counts as " +
          c.label +
          ". Otherwise " +
          b.label +
          ".",
      ),
    );
  } else {
    put(
      "rule",
      t(
        "按目标值从低到高排序。结果落到边界时，归入对应的外侧情景。",
        "Targets define the order. The two outer scenarios include their boundaries.",
      ),
    );
  }
  $("verdict").replaceChildren(
    node("strong", t("兑现情景 ", "Outcome ") + result.winner),
    node("span", "Brier " + num(result.brier) + "   ·   RPS " + num(result.rps)),
  );
}
$("slider").oninput = () => {
  const [min, max] = bounds(),
    fraction = Number($("slider").value) / 1000;
  const raw = min * (1 - fraction) + max * fraction;
  value = demo ? Math.round(raw * 100) / 100 : raw;
  showCase();
};
$("reset").onclick = () => selectRow(selected);
$("choose").onchange = () => selectRow(Number($("choose").value));

// SVG axes use the same dimensions in both plots. All labels are text nodes.
function svg(parent, tag, attrs, label = "") {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  el.textContent = label;
  parent.append(el);
  return el;
}
function chart(id, title, top, fmt) {
  $(id).replaceChildren();
  const plot = svg($(id), "svg", { viewBox: "0 0 452 220", role: "group", "aria-label": title });
  const x = (n) => 46 + 382 * n,
    y = (n) => 180 - (159 * n) / top;
  for (let j = 0; j <= 4; j++) {
    const v = (top * j) / 4;
    svg(plot, "line", { x1: x(0), x2: x(1), y1: y(v), y2: y(v), stroke: "#dfe6e5" });
    svg(plot, "text", { x: 38, y: y(v) + 4, "text-anchor": "end" }, fmt(v));
  }
  function bottom(n, label, anchor = "middle") {
    svg(plot, "text", { x: x(n), y: 205, "text-anchor": anchor }, label);
  }
  function line(points, color, dash = "", width = 2.4) {
    svg(plot, "polyline", {
      points: points.map((p) => x(p[0]) + "," + y(p[1])).join(" "),
      fill: "none",
      stroke: color,
      "stroke-width": width,
      "stroke-dasharray": dash,
      "stroke-linejoin": "round",
    });
  }
  return { plot, x, y, bottom, line };
}
function calibration() {
  const role = $("role").value;
  const result = role === "all" ? data.calibration : data.by_role[role];
  const { bins } = result;
  put("calTitle", t("预测概率与实际频率", "Reliability curve"));
  put(
    "calText",
    t(
      "横轴为预测概率，纵轴为实际频率。虚线表示两者相等。",
      "Predicted probability (x) vs. observed frequency (y). Dashes show equality.",
    ),
  );
  const { plot, x, y, bottom, line } = chart("cal", $("calTitle").textContent, 1, (v) => pct(v, 0));
  for (let i = 0; i <= 4; i++) bottom(i / 4, pct(i / 4, 0));
  line(
    [
      [0, 0],
      [1, 1],
    ],
    "#8b9f9c",
    "5 5",
    1.5,
  );
  line(
    bins.map((b) => [b.predicted, b.observed]),
    "#138577",
  );
  const description = (b) =>
    t(
      "预测 " + pct(b.predicted) + "，实际 " + pct(b.observed) + "，共 " + b.count + " 个情景。",
      "Predicted " + pct(b.predicted) + " · Observed " + pct(b.observed) + " · n = " + b.count,
    );
  const note = () =>
    put(
      "calDetail",
      t("分档加权偏差 ", "Weighted gap ") +
        points(result.ece) +
        " · " +
        t("悬停查看各档", "Hover for bins"),
    );
  note();
  for (const b of bins) {
    const point = svg(plot, "circle", {
      cx: x(b.predicted),
      cy: y(b.observed),
      r: 5.6,
      fill: "#087567",
      stroke: "white",
      "stroke-width": 1.6,
      tabindex: 0,
      "aria-label": description(b),
    });
    const show = () => put("calDetail", description(b));
    point.onmouseenter = point.onfocus = point.onclick = show;
    point.onmouseleave = point.onblur = note;
  }
}
function drift() {
  put("driftTitle", t("滚动 Brier 分数", "Rolling Brier score"));
  put("driftWindow", t("每 " + d.window + " 条滚动计算", d.window + "-forecast window"));
  put(
    "driftText",
    t(
      "按结算时间排列。实线越低，概率预测误差越小。",
      "Ordered by resolution. Lower values indicate smaller probability errors.",
    ),
  );
  const series = [];
  let total = 0;
  rows.forEach((r, i) => {
    total += r.brier;
    if (i >= d.window) total -= rows[i - d.window].brier;
    if (i >= d.window - 1) series.push({ row: r, mean: Math.max(0, total / d.window) });
  });
  $("drift").replaceChildren();
  if (series.length) {
    const max = Math.max(
      0.1,
      series.reduce((n, v) => Math.max(v.mean, n), 0),
      d.history_brier || 0,
    );
    const ceiling = Math.ceil(max * 25 + 0.05) / 25;
    const { plot, x, y, bottom, line } = chart("drift", $("driftTitle").textContent, ceiling, (v) =>
      num(v, 2),
    );
    const position = (i) => (series.length === 1 ? 0.5 : i / (series.length - 1));
    if (d.delta !== null)
      line(
        [
          [0, d.history_brier],
          [1, d.history_brier],
        ],
        "#8b9f9c",
        "5 5",
        1.5,
      );
    line(
      series.map((b, i) => [position(i), b.mean]),
      "#087567",
    );
    const last = series.length - 1;
    const tick = (i) => date(series[i].row.resolved_at);
    if (last > 0) {
      bottom(0, tick(0), "start");
      bottom(1, tick(last), "end");
    }
    if (last >= 2 || last === 0) bottom(0.5, tick(Math.floor(last / 2)));
    const mark = svg(plot, "circle", {
      cx: x(position(last)),
      cy: y(series[last].mean),
      r: 5,
      fill: "#087567",
      stroke: "white",
      "stroke-width": 2,
    });
    plot.onpointermove = (event) => {
      const box = plot.getBoundingClientRect();
      const j = Math.round(
        last * Math.max(0, Math.min(1, (((event.clientX - box.left) / box.width) * 452 - 46) / 382)),
      );
      mark.setAttribute("cx", x(position(j)));
      mark.setAttribute("cy", y(series[j].mean));
      put(
        "driftDetail",
        date(series[j].row.resolved_at) + " · " + series[j].row.id + " · Brier " + num(series[j].mean),
      );
    };
    plot.onpointerleave = () => {
      mark.setAttribute("cx", x(position(last)));
      mark.setAttribute("cy", y(series[last].mean));
      note();
    };
  }
  function note() {
    put(
      "driftDetail",
      d.delta === null
        ? t(
            "至少需要 " + 2 * d.window + " 条已结算记录才能比较。",
            "Need " + 2 * d.window + " resolved records for comparison.",
          )
        : t(
            "此前 " +
              d.history_count +
              " 条均值（虚线）" +
              num(d.history_brier) +
              "，最近 " +
              d.recent_count +
              " 条均值 " +
              num(d.recent_brier) +
              "。",
            "Prior " +
              d.history_count +
              " (dashed) " +
              num(d.history_brier) +
              " · Recent " +
              d.recent_count +
              " " +
              num(d.recent_brier),
          ),
    );
  }
  note();
}
function ledger() {
  const status = $("status").value,
    q = $("search").value.trim().toLowerCase();
  let records = status === "pending" ? [...pending].reverse() : [...rows].reverse();
  if (status === "worst") records.sort((a, b) => b.rps - a.rps);
  records = records.filter((r) => r.id.toLowerCase().includes(q));
  const size = 8,
    start = page * size;
  put("ledgerTitle", t("逐条核对", "Forecast ledger"));
  const header = node("tr");
  const names =
    status === "pending"
      ? [
          "ID",
          t("预测时间 · UTC", "Issued · UTC"),
          t("低位目标", "Low"),
          t("中位目标", "Middle"),
          t("高位目标", "High"),
        ]
      : [
          "ID",
          t("结算时间 · UTC", "Resolved · UTC"),
          t("实际值", "Actual"),
          t("兑现情景", "Outcome"),
          t("原预测概率", "Probability"),
          "Brier",
          "RPS",
        ];
  names.forEach((n) => header.append(node("th", n)));
  $("columns").replaceChildren(header);
  $("body").replaceChildren();
  for (const row of records.slice(start, start + size)) {
    const tr = node("tr"),
      cell = node("td");
    tr.append(cell);
    if (status === "pending") {
      cell.textContent = row.id;
      tr.append(node("td", stamp(row.issued_at)));
      for (const item of row.scenarios)
        tr.append(node("td", item.label + " · " + unit(item.target) + " · " + pct(item.probability)));
    } else {
      const btn = node("button", row.id);
      btn.onclick = () => selectRow(rows.indexOf(row), true);
      cell.append(btn);
      if (row === rows[selected]) tr.className = "sel";
      const p = row.scenarios.find((x) => x.label === row.winner).probability;
      for (const v of [
        stamp(row.resolved_at),
        unit(row.actual),
        row.winner,
        pct(p),
        num(row.brier),
        num(row.rps),
      ])
        tr.append(node("td", v));
    }
    $("body").append(tr);
  }
  put(
    "count",
    records.length
      ? start + 1 + " – " + Math.min(start + size, records.length) + " / " + records.length
      : t("没有匹配记录", "No matching records"),
  );
  put("prev", t("上一页", "Previous"));
  put("next", t("下一页", "Next"));
  $("prev").disabled = page === 0;
  $("next").disabled = start + size >= records.length;
}
function render() {
  overview();
  if (rows.length) {
    options(
      "choose",
      rows.map((r, i) => [i, r.id]).reverse(),
      selected,
      t("选择记录", "Select forecast"),
    );
    showCase();
    options(
      "role",
      [
        ["all", t("全部情景", "All scenarios")],
        ["low", t("低位", "Low")],
        ["middle", t("中位", "Middle")],
        ["high", t("高位", "High")],
      ],
      $("role").value || "all",
      t("校准分组", "Calibration group"),
    );
    calibration();
    drift();
  }
  options(
    "status",
    [
      ["resolved", t("最近结算", "Most recent")],
      ["worst", t("RPS 从高到低", "Highest RPS")],
      ["pending", t("待结算", "Pending")],
    ],
    $("status").value || (rows.length ? "resolved" : "pending"),
    t("记录顺序", "Record order"),
  );
  $("search").placeholder = t("搜索 ID", "Search ID");
  $("search").setAttribute("aria-label", $("search").placeholder);
  ledger();
}
$("prev").onclick = () => {
  page--;
  ledger();
};
$("next").onclick = () => {
  page++;
  ledger();
};
$("search").oninput = $("status").onchange = () => {
  page = 0;
  ledger();
};
$("lang").onclick = () => {
  zh = !zh;
  render();
};
$("role").onchange = calibration;
$("export").onclick = () => {
  const link = node("a");
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  link.download = demo ? "scenariomark-demo.json" : "scenariomark.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 3000);
};
render();
