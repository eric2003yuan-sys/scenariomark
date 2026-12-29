/* Offline scoring for the two worked examples. All user data stays in memory. */
"use strict";
const ForecastTrial = (() => {
  const max = 8 * 1024 * 1024;
  function check(ok, why) {
    if (!ok) throw Error(why);
  }
  function clean(value, name) {
    check(
      typeof value === "string" &&
        value.trim() &&
        value === value.trim() &&
        value.length <= 180 &&
        !/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/.test(value),
      "Check " + name + ". Use nonempty text without outer spaces.",
    );
    return value;
  }
  function number(s, name) {
    check(
      typeof s === "string" && /^(?:0(?:\.\d+)?|1(?:\.0+)?|\.\d+)$/.test(s),
      "Check " + name + ". Use a decimal probability from 0 to 1.",
    );
    const z = Number(s);
    check(Number.isFinite(z) && z >= 0 && z <= 1, "Check " + name);
    return z;
  }
  function time(s, name, day = false) {
    const re = day
      ? /^\d{4}-\d{2}-\d{2}$/
      : /^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,3})?Z$/;
    const v = Date.parse(s);
    check(
      re.test(s) &&
        Number.isFinite(v) &&
        new Date(v).toISOString().slice(0, 10) === s.slice(0, 10),
      "Invalid " +
        name +
        ". " +
        (day ? "Use YYYY-MM-DD." : "Use a UTC time like 2025-04-10T12:00:00Z."),
    );
    return v;
  }
  function table(text, formats) {
    check(
      typeof text === "string" && text.length <= max,
      "Use one table up to 8 MB.",
    );
    const raw = text.replace(/^\uFEFF/, "").replace(/^(?:\r\n?|\n)+/, "");
    const line = raw.split(/\r?\n|\r/, 1)[0];
    const sep = line.includes("\t") ? "\t" : ",";
    const head = line
      .split(sep)
      .map((t) => t.replace(/^"([^"]*)"$/, "$1"))
      .join(",");
    check(
      formats.includes(head),
      "Unexpected header. Use the template, including its header row.",
    );
    const data = parseDelimited(raw, head, sep, "Table");
    check(
      data.length && data.length <= 50000,
      "Use 1 to 50,000 records with a header.",
    );
    return [head, data];
  }
  const avg = (a) =>
    a.length ? a.reduce((x, y) => x + y, 0) / a.length : null;
  const groups = (data, key) => {
    const g = new Map();
    for (const r of data) {
      const k = key(r);
      if (!g.has(k)) g.set(k, []);
      g.get(k).push(r);
    }
    return [...g.entries()].sort((a, b) =>
      a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0,
    );
  };
  const iso = (t) => new Date(t).toISOString();
  const month = (t) => iso(t).slice(0, 7);
  const firstHeader = "market_id,forecasted_at,p_yes";
  const matchHeader = "event_id,event_date,p_away,p_draw,p_home,result";
  const nativeHeader =
    "fixture_id,kickoff_utc,league,league_slug,country,home_team,away_team,home_score,away_score,result,p_home,p_draw,p_away,lambda_home,lambda_away,pick,pick_correct,model_version,match_url";

  function markets(csv, json, hours = 0) {
    check([0, 24, 168].includes(hours), "Choose a supported lead time.");
    const [, rows] = table(csv, [firstHeader]);
    check(
      typeof json === "string" && json.length <= max,
      "Use a JSON file up to 8 MB.",
    );
    let raw;
    try {
      raw = JSON.parse(json);
    } catch {
      throw Error(
        "Invalid JSON. Paste a Manifold market object or an array of market objects.",
      );
    }
    if (!Array.isArray(raw)) raw = [raw];
    check(
      raw.length > 0 && raw.length <= 50000,
      "Provide between 1 and 50,000 market objects.",
    );
    const all = new Map(),
      seen = new Set(),
      candidates = [],
      excluded = [];
    for (const m of raw) {
      check(
        m && typeof m === "object" && !Array.isArray(m),
        "Expected Manifold market objects.",
      );
      const id = clean(m.id, "market id");
      check(
        !all.has(id),
        "Duplicate market ID in the resolution file. Use a single export per market.",
      );
      check(
        typeof m.outcomeType === "string" && typeof m.isResolved === "boolean",
        "Missing outcomeType or isResolved. Use the Manifold market response.",
      );
      all.set(id, m);
    }
    const ms = (t) => Number.isSafeInteger(t) && t >= 1e12 && t < 1e13;
    const used = new Set();
    for (const r of rows) {
      const key = " on line " + r.line;
      check(r.length === 3, "Expected three columns" + key + ".");
      const id = clean(r[0], "market_id" + key);
      const t = time(r[1], "forecasted_at" + key);
      const p = number(r[2], "p_yes" + key);
      const token = JSON.stringify([id, t]);
      check(
        !seen.has(token),
        "Duplicate market and issue time" +
          key +
          ". Give each revision a distinct timestamp.",
      );
      seen.add(token);
      const m = all.get(id);
      if (m) used.add(id);
      const skip = (reason) =>
        excluded.push({ id, issued: iso(t), p, reason, line: r.line });
      if (!m) {
        skip("No matching market");
        continue;
      }
      if (m.outcomeType !== "BINARY") {
        skip("Not binary");
        continue;
      }
      if (!m.isResolved) {
        skip("Unresolved");
        continue;
      }
      if (!["YES", "NO"].includes(m.resolution)) {
        skip(
          m.resolution === "CANCEL"
            ? "Cancelled"
            : m.resolution === "MKT"
              ? "Fractional resolution"
              : "Unsupported resolution",
        );
        continue;
      }
      if (![m.createdTime, m.resolutionTime, m.closeTime].every(ms)) {
        skip("Missing or invalid market time");
        continue;
      }
      const stop = Math.min(m.closeTime, m.resolutionTime);
      if (stop <= m.createdTime) {
        skip("Market time conflict");
        continue;
      }
      if (t < m.createdTime) {
        skip("Before creation");
        continue;
      }
      if (t >= stop) {
        skip("At or after cutoff");
        continue;
      }
      if (t > stop - hours * 3600000) {
        skip("Insufficient lead");
        continue;
      }
      const y = Number(m.resolution === "YES");
      candidates.push({
        id,
        t,
        issued: iso(t),
        p,
        y,
        loss: (p - y) ** 2,
        cutoff: iso(stop),
        resolved: iso(m.resolutionTime),
        period: month(m.resolutionTime),
        line: r.line,
      });
    }
    const items = groups(candidates, (r) => r.id).map(([id, set]) => {
      set.sort((x, y) => x.t - y.t);
      const a = set[0],
        z = set.at(-1);
      return {
        id,
        period: z.period,
        issued: z.issued,
        cutoff: z.cutoff,
        resolved: z.resolved,
        observed: z.y,
        first: a.p,
        last: z.p,
        n: set.length,
        firstLoss: a.loss,
        loss: z.loss,
        saved: set.length > 1 ? a.loss - z.loss : null,
        history: set.map((v) => ({
          issued: v.issued,
          p: v.p,
          loss: v.loss,
          line: v.line,
        })),
      };
    });
    function stats(g) {
      const paired = g.filter((x) => x.n > 1);
      return {
        n: g.length,
        loss: avg(g.map((x) => x.loss)),
        given: avg(g.map((x) => x.last)),
        rate: avg(g.map((x) => x.observed)),
        paired: paired.length,
        prior: avg(paired.map((x) => x.firstLoss)),
        latest: avg(paired.map((x) => x.loss)),
        saved: avg(paired.map((x) => x.saved)),
        helped: paired.filter((x) => x.saved > 1e-12).length,
        hurt: paired.filter((x) => x.saved < -1e-12).length,
      };
    }
    return {
      schema: "scenariomark.manifold.v1",
      hours,
      rows: rows.length,
      markets: all.size,
      unmatched: all.size - used.size,
      eligible: candidates.length,
      summary: stats(items),
      periods: groups(items, (x) => x.period).map(([period, g]) => ({
        period,
        ...stats(g),
      })),
      items,
      excluded,
    };
  }

  function football(csv, allow = false) {
    const [head, rows] = table(csv, [matchHeader, nativeHeader]);
    const native = head === nativeHeader;
    const seen = new Set();
    const items = [];
    const outcomes = ["2", "X", "1"];
    const sumsq = (p, y) => p.map((x, i) => (x - Number(y === i)) ** 2);
    const maximum = allow ? 0.000100000001 : 1e-12;
    for (const r of rows) {
      const key = " on line " + r.line;
      check(
        r.length === (native ? 19 : 6),
        "Unexpected column count" + key + ".",
      );
      const id = clean(r[0], "match ID" + key);
      check(
        !seen.has(id),
        "Duplicate match ID" + key + ". Keep one row for each settled match.",
      );
      seen.add(id);
      const t = time(r[1], "match date" + key, !native);
      const p = (native ? [r[12], r[11], r[10]] : r.slice(2, 5)).map((x) =>
        number(x, "probabilities" + key),
      );
      const total = p.reduce((a, b) => a + b, 0);
      check(
        Math.abs(total - 1) <= maximum,
        "Probabilities do not sum to 1" +
          key +
          ". " +
          (allow
            ? "The rounding limit is 0.0001."
            : "For rounded source files, explicitly allow totals within 0.0001."),
      );
      const scaled = Math.abs(total - 1) > 1e-12;
      const probabilities = scaled ? p.map((x) => x / total) : p;
      const result = r[native ? 9 : 5];
      check(
        outcomes.includes(result),
        "Result" + key + " must be 1 (home), X (draw) or 2 (away).",
      );
      if (native) {
        check(
          [r[7], r[8]].every((s) => /^\d{1,3}$/.test(s)),
          "Missing or invalid final score" + key + ".",
        );
        check(
          result === (+r[7] === +r[8] ? "X" : +r[7] > +r[8] ? "1" : "2"),
          "Final score disagrees with result" + key + ".",
        );
      }
      const y = outcomes.indexOf(result),
        parts = sumsq(probabilities, y);
      const loss = avg(parts);
      const trial = avg(
        sumsq(
          probabilities.map((x) => 0.9 * x + 0.1 / 3),
          y,
        ),
      );
      const rps = (parts[0] + parts[2]) / 2;
      const group = native ? clean(r[2], "league" + key) : "All matches";
      items.push({
        id,
        date: r[1],
        period: month(t),
        group,
        result,
        p: probabilities,
        total,
        scaled,
        loss,
        rps,
        trial,
        saved: loss - trial,
        parts: parts.map((x) => x / 3),
        line: r.line,
      });
    }
    function stats(set) {
      const parts = outcomes.map((code, i) => ({
        code,
        assigned: avg(set.map((t) => t.p[i])),
        rate: avg(set.map((t) => Number(t.result === code))),
        count: set.filter((t) => t.result === code).length,
        contribution: avg(set.map((t) => t.parts[i])),
      }));
      return {
        n: set.length,
        scaled: set.filter((t) => t.scaled).length,
        loss: avg(set.map((t) => t.loss)),
        rps: avg(set.map((t) => t.rps)),
        trial: avg(set.map((t) => t.trial)),
        saved: avg(set.map((t) => t.saved)),
        hurt: set.filter((t) => t.saved < -1e-12).length,
        parts,
      };
    }
    return {
      schema: "scenariomark.football.v1",
      native,
      allow,
      summary: stats(items),
      periods: groups(items, (x) => x.period).map(([period, g]) => ({
        period,
        ...stats(g),
      })),
      leagues: groups(items, (x) => x.group).map(([group, g]) => ({
        group,
        ...stats(g),
      })),
      items,
    };
  }
  return { markets, football, firstHeader, matchHeader, nativeHeader };
})();
if (typeof module !== "undefined") module.exports = ForecastTrial;
