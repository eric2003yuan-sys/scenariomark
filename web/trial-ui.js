"use strict";
(() => {
  const $ = (id) => document.getElementById(id);
  const example = JSON.parse($("examples").textContent);
  const binary = example.type === "markets";
  const inputs = binary ? ["csv", "json"] : ["csv"];
  const node = (tag, t, cls = "") => {
    const a = document.createElement(tag);
    a.textContent = t;
    a.className = cls;
    return a;
  };
  const fmt = (x, n = 5) => (x == null ? "—" : x.toFixed(n));
  const pc = (x) => (x == null ? "—" : (100 * x).toFixed(2) + "%");
  function sign(x, scale = 1, n = 5, suffix = "") {
    if (x == null) return "—";
    const k = Math.abs(x) < 1e-12 ? 0 : x * scale;
    return (
      (k > 0 ? "+" : "") +
      (k !== 0 && Math.abs(k) < 0.5 * 10 ** -n ? k.toPrecision(2) : fmt(k, n)) +
      suffix
    );
  }
  const effect = (x) =>
    node(
      "span",
      sign(x),
      x == null || Math.abs(x) < 1e-12 ? "" : x > 0 ? "good" : "bad",
    );
  function bar(x, max, negative = false) {
    const box = node("div", "", "track" + (negative ? " fail" : "")),
      i = node("i", "");
    i.style.width = Math.round((90 * x) / Math.max(max, 1e-12)) + "px";
    box.append(i, node("b", fmt(x)));
    return box;
  }
  function add(key, vals, th = false) {
    const row = node("tr", "");
    for (const val of vals) {
      const cell = node(th ? "th" : "td", "");
      if (th) cell.scope = "col";
      cell.append(val);
      row.append(cell);
    }
    $(key).append(row);
  }
  function header(key, cols) {
    $(key).replaceChildren();
    add(key, cols, true);
  }
  function card(title, amount, note) {
    const x = node("div", "");
    x.append(
      node("span", title),
      node("b", amount, String(amount).startsWith("-") ? "decline" : ""),
      node("small", note),
    );
    $("score").append(x);
  }
  const role = { 1: "Home", 2: "Away", X: "Draw" };
  let results = null,
    from = "demo",
    page = 0,
    records = [];
  const serial = { csv: 0, json: 0 },
    reading = new Set();
  function clearScores(msg = "") {
    results = null;
    records = [];
    page = 0;
    $("results").hidden = true;
    $("save").disabled = true;
    $("error").textContent = msg;
    $("error").hidden = !msg;
    for (const key of [
      "score",
      "topRows",
      "timeRows",
      "rowList",
      "detail",
      "context",
      "source",
      "finding",
      "support",
      "showing",
    ])
      $(key).replaceChildren();
  }
  function cancelFiles() {
    for (const k of inputs) {
      serial[k]++;
      $(k + "File").value = "";
    }
    reading.clear();
    $("run").disabled = false;
  }
  function panel(visible) {
    $("paste").hidden = !visible;
    $("open").setAttribute("aria-expanded", String(visible));
    $("open").textContent = visible ? "Hide inputs" : example.primary;
  }
  function resetInputs() {
    cancelFiles();
    clearScores();
    $("find").value = "";
    for (const k of inputs) $(k).value = "";
    if (binary) $("lead").value = "0";
    else $("round").checked = false;
    from = "local";
  }
  for (const k of inputs) {
    $(k).addEventListener("input", () => {
      serial[k]++;
      $(k + "File").value = "";
      reading.delete(k);
      $("run").disabled = reading.size > 0;
      clearScores();
      from = "local";
    });
    $(k + "File").addEventListener("change", async () => {
      const file = $(k + "File").files[0];
      const mark = ++serial[k];
      clearScores();
      $(k).value = "";
      from = "local";
      reading.delete(k);
      if (!file) {
        $("run").disabled = reading.size > 0;
        return;
      }
      reading.add(k);
      $("run").disabled = true;
      try {
        if (file.size > 8 * 1024 * 1024) throw Error();
        const text = await file.text();
        if (serial[k] === mark) $(k).value = text;
      } catch {
        if (serial[k] === mark)
          clearScores("Cannot read this file. Check its format and size.");
      } finally {
        if (serial[k] === mark) reading.delete(k);
        $("run").disabled = reading.size > 0;
      }
    });
  }
  function binarySummary(d) {
    const s = d.summary;
    card("Markets scored", s.n, d.eligible + " eligible forecasts");
    card("Last Brier", fmt(s.loss), "One vote per market");
    card("Revision savings", sign(s.saved), s.paired + " revised markets");
    card("Rows excluded", d.excluded.length, d.rows + " submitted forecasts");
    $("context").textContent =
      d.markets + " resolution records · " + d.unmatched + " without a log row";
    $("kind").textContent = "Binary Brier";
    $("finding").textContent = !s.n
      ? "No eligible forecasts. Inspect the excluded rows below."
      : !s.paired
        ? "There is only one eligible forecast per scored market. Add earlier dated estimates to compare revisions."
        : s.helped +
          " improved, " +
          s.hurt +
          " worsened and " +
          (s.paired - s.helped - s.hurt) +
          " tied. On revised markets, first loss was " +
          fmt(s.prior) +
          " and last loss was " +
          fmt(s.latest) +
          ". " +
          (Math.abs(s.saved) < 1e-12
            ? "The average stayed level."
            : s.saved > 0
              ? "The last estimates had lower average error."
              : "The last estimates had higher average error.");
    header("topHead", [
      "Forecasts",
      "Markets",
      "Mean P(YES)",
      "YES rate",
      "Brier loss",
    ]);
    const revised = d.items.filter((x) => x.n > 1);
    const avg = (arr, k) =>
      arr.length ? arr.reduce((z, x) => z + x[k], 0) / arr.length : null;
    const high = Math.max(s.loss || 0, s.prior || 0, s.latest || 0);
    add("topRows", [
      "All · last eligible",
      s.n,
      pc(s.given),
      pc(s.rate),
      s.n ? bar(s.loss, high) : "—",
    ]);
    for (const [title, field, b] of [
      ["Revised only · first", "first", s.prior],
      ["Revised only · last", "last", s.latest],
    ]) {
      add("topRows", [
        title,
        s.paired,
        pc(avg(revised, field)),
        pc(avg(revised, "observed")),
        s.paired ? bar(b, high, b === s.latest && b > s.prior) : "—",
      ]);
    }
    $("support").textContent =
      "A positive saving means less error. Later estimates can use new information. Timing alone can account for a difference. " +
      (s.paired < 200
        ? "Fewer than 200 paired markets. Treat the result as descriptive."
        : "Shared events can make markets dependent.");
    header("timeHead", [
      "Resolved (UTC)",
      "Markets",
      "Mean P(YES)",
      "YES rate",
      "Last Brier",
      "Revised",
      "First vs last savings",
    ]);
    for (const p of d.periods)
      add("timeRows", [
        p.period,
        p.n,
        pc(p.given),
        pc(p.rate),
        fmt(p.loss),
        p.paired,
        effect(p.saved),
      ]);
    if (!d.periods.length) add("timeRows", ["No scored markets"]);
  }
  function leagueTable() {
    $("timeRows").replaceChildren();
    const d = results;
    const byLeague = $("group").value === "league";
    header("timeHead", [
      byLeague ? "Competition" : "Match month",
      "Matches",
      "Brier / 3",
      "RPS",
      "Away loss",
      "Draw loss",
      "Home loss",
      "Trial savings",
    ]);
    for (const p of byLeague ? d.leagues : d.periods)
      add("timeRows", [
        byLeague ? p.group : p.period,
        p.n,
        fmt(p.loss),
        fmt(p.rps),
        ...p.parts.map((x) => fmt(x.contribution)),
        effect(p.saved),
      ]);
  }
  function footballSummary(d) {
    const s = d.summary;
    card("Settled matches", s.n, s.scaled + " rounded rows rescaled");
    card("Mean Brier", fmt(s.loss), "Sum convention " + fmt(s.loss * 3));
    card("Ranked probability score", fmt(s.rps), "Away · draw · home");
    card("Trial savings", sign(s.saved), "10% uniform blend");
    $("context").textContent = d.native
      ? "Football Analytics format · " + d.leagues.length + " competitions"
      : "Six-column format · " + d.periods.length + " match months";
    $("kind").textContent = "Three-way Brier";
    const high = Math.max(...s.parts.map((x) => x.contribution));
    const largest = s.parts.filter(
      (x) => Math.abs(x.contribution - high) <= 1e-12,
    );
    $("finding").textContent =
      (largest.length > 1
        ? "Several outcomes share the largest contribution."
        : role[largest[0].code] +
          " results contribute the most to the average error.") +
      " A high contribution can reflect how variable that outcome is. Compare the mean forecast with the observed rate before changing the model.";
    header("topHead", [
      "Outcome",
      "Results",
      "Mean forecast",
      "Observed",
      "Observed − forecast",
      "Brier contribution",
    ]);
    for (const p of [...s.parts].reverse())
      add("topRows", [
        role[p.code],
        p.count,
        pc(p.assigned),
        pc(p.rate),
        sign(p.rate - p.assigned, 100, 2, " pp"),
        bar(p.contribution, high),
      ]);
    $("support").textContent =
      "Mixing each forecast with 10% equal probabilities " +
      (Math.abs(s.saved) < 1e-12
        ? "left mean error unchanged"
        : s.saved > 0
          ? "lowered mean error"
          : "increased mean error") +
      " (" +
      fmt(s.loss) +
      " → " +
      fmt(s.trial) +
      "). It raised error on " +
      s.hurt +
      " matches. This is a simulation on the same matches. No future performance is implied.";
    $("group").value = "month";
    $("group").disabled = !d.native;
    leagueTable();
  }
  function detail(x) {
    let body = "";
    if (binary) {
      if (x.reason)
        body =
          "Line " +
          x.line +
          " · " +
          x.id +
          " · " +
          x.issued +
          " · P(YES) " +
          pc(x.p) +
          " · " +
          x.reason;
      else
        body =
          x.id +
          " · Cutoff " +
          x.cutoff +
          " · Resolved " +
          x.resolved +
          " · " +
          (x.observed ? "YES" : "NO") +
          " · " +
          x.history.map((v) => v.issued + "  " + pc(v.p)).join(" → ");
    } else
      body =
        "Line " +
        x.line +
        " · " +
        x.id +
        " · " +
        x.date +
        " · " +
        x.group +
        " · Actual " +
        role[x.result] +
        " · Source total " +
        fmt(x.total, 6) +
        (x.scaled ? " (rescaled)" : "") +
        " · RPS " +
        fmt(x.rps) +
        " · Trial Brier " +
        fmt(x.trial);
    $("detail").textContent = body;
  }
  function draw() {
    const partial = records.slice(page * 10, page * 10 + 10);
    $("rowList").replaceChildren();
    const excluded = $("view").value === "skipped";
    header(
      "rowHead",
      binary
        ? excluded
          ? ["Market", "Line", "Forecast time (UTC)", "P(YES)", "Exclusion"]
          : [
              "Market",
              "Resolved",
              "Forecasts",
              "First P(YES)",
              "Last P(YES)",
              "Result",
              "Last Brier",
              "Savings",
            ]
        : [
            "Match",
            "Date",
            "Home",
            "Draw",
            "Away",
            "Result",
            "Brier / 3",
            "Savings",
          ],
    );
    for (const x of partial) {
      const b = node("button", x.id);
      b.onclick = () => detail(x);
      if (binary) {
        add(
          "rowList",
          excluded
            ? [b, x.line, x.issued, pc(x.p), x.reason]
            : [
                b,
                x.period,
                x.n,
                pc(x.first),
                pc(x.last),
                x.observed ? "YES" : "NO",
                fmt(x.loss),
                effect(x.saved),
              ],
        );
      } else
        add("rowList", [
          b,
          x.date.slice(0, 10),
          pc(x.p[2]),
          pc(x.p[1]),
          pc(x.p[0]),
          role[x.result],
          fmt(x.loss),
          effect(x.saved),
        ]);
    }
    if (partial.length) detail(partial[0]);
    else $("detail").textContent = "No records match this filter.";
    $("showing").textContent = records.length
      ? page * 10 +
        1 +
        "–" +
        (page * 10 + partial.length) +
        " of " +
        records.length
      : "0 records";
    $("prev").disabled = page <= 0;
    $("next").disabled = (page + 1) * 10 >= records.length;
  }
  function refine() {
    if (!results) return;
    const k = $("view").value,
      needle = $("find").value.trim().toLowerCase();
    records = (k === "skipped" ? results.excluded : results.items).filter(
      (x) =>
        (k !== "hurt" || x.saved < -1e-12) &&
        (k !== "paired" || x.n > 1) &&
        (k !== "round" || x.scaled) &&
        [x.id, x.group, x.date, x.period, x.reason, x.issued]
          .join(" ")
          .toLowerCase()
          .includes(needle),
    );
    if (k !== "skipped")
      records.sort((x, y) =>
        k === "hurt" ? x.saved - y.saved : y.loss - x.loss,
      );
    page = 0;
    draw();
  }
  function run() {
    if (reading.size) return;
    clearScores();
    try {
      const d = binary
        ? ForecastTrial.markets(
            $("csv").value,
            $("json").value,
            Number($("lead").value),
          )
        : ForecastTrial.football($("csv").value, $("round").checked);
      results = d;
      const sampleLog = $("csv").value.trim() === example.csv.trim();
      const exampleMarket =
        binary && $("json").value.trim() === example.json.trim();
      const marked = binary && $("csv").value.trim() === example.guide.trim();
      $("source").textContent = marked
        ? "Fictional forecast log"
        : sampleLog && (!binary || exampleMarket)
          ? example.label
          : sampleLog || exampleMarket
            ? "Contains example input"
            : "Local input";
      if (binary) binarySummary(d);
      else footballSummary(d);
      $("view").replaceChildren();
      for (const [k, title] of [
        ["all", "Largest errors"],
        ["hurt", "Increased error"],
        ...(binary
          ? [
              ["paired", "Revised markets"],
              ["skipped", "Excluded rows (" + d.excluded.length + ")"],
            ]
          : [["round", "Rescaled matches"]]),
      ])
        $("view").add(new Option(title, k));
      $("view").value = binary && !d.items.length ? "skipped" : "all";
      $("find").value = "";
      refine();
      $("results").hidden = false;
      $("save").disabled = false;
    } catch (e) {
      clearScores(e.message);
    }
  }
  function loadDemo(show) {
    resetInputs();
    for (const k of inputs) $(k).value = example[k];
    if (!binary) $("round").checked = true;
    from = "demo";
    panel(show);
    run();
  }
  $("open").onclick = () => {
    if ($("paste").hidden) {
      if (from === "demo") resetInputs();
      panel(true);
      $("csv").focus();
    } else panel(false);
  };
  $("clear").onclick = () => {
    resetInputs();
    panel(true);
  };
  $("fill").onclick = () => loadDemo(true);
  $("run").onclick = () => {
    run();
    if (results) $("results").scrollIntoView({ block: "start" });
  };
  $("demo").onclick = () => loadDemo(false);
  if (binary) {
    $("lead").onchange = run;
    $("guide").onclick = () => {
      resetInputs();
      panel(true);
      $("csv").value = example.guide;
      from = "guide";
      $("json").focus();
    };
  } else {
    $("round").onchange = () => {
      if (results) run();
    };
    $("group").onchange = () => {
      if (results) leagueTable();
    };
  }
  $("view").onchange = refine;
  $("find").oninput = refine;
  $("next").onclick = () => {
    page++;
    draw();
  };
  $("prev").onclick = () => {
    page--;
    draw();
  };
  $("save").onclick = () => {
    if (!results) return;
    const a = node("a", "");
    const u = URL.createObjectURL(
      new Blob(
        [
          JSON.stringify(
            { ...results, origin: $("source").textContent },
            null,
            2,
          ),
        ],
        { type: "application/json" },
      ),
    );
    a.href = u;
    a.download = "scenariomark-" + example.type + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(u), 3000);
  };
  if (location.hash === "#paste") {
    resetInputs();
    panel(true);
  } else loadDemo(false);
})();
