"use strict";
const HEADER = "month,market,bin_low,bin_high,n,mean_predicted,observed_rate";
const FOCUS = 5;
const GLOBAL = 313,
  LOCAL = 644;
const FORMAT = ["1X2_home", "1X2_draw", "1X2_away"];
const LAST = "2026-11";
function roundUnits(token, label) {
  if (!/^(0(\.[0-9]{1,4})?|1(\.0{1,4})?|\.[0-9]{1,4})$/.test(token))
    throw Error(
      label +
        " must be a fraction between 0 and 1 with up to four decimal places.",
    );
  return Math.round(Number(token) * 10000);
}
function parseHome(text, profiles) {
  if (text.length > 5000000) throw Error("Choose a monthly table under 5 MB.");
  // Ignore space-only separators without stripping empty TSV fields.
  const src = text.replace(/^\uFEFF/, "").replace(/^ +$/gm, "");
  const first = src.split(/\r\n?|\n/).find((line) => line.length);
  const delim = first?.includes("\t") ? "\t" : ",";
  const lines = parseDelimited(src, HEADER, delim, "Table");
  if (!lines.length) throw Error("A header alone has no observations.");
  const series = new Map(),
    previous = new Map(),
    seen = new Set(),
    history = new Set();
  let eligible = 0,
    ignored = 0;
  for (const row of lines) {
    const [month, rawMarket, a, b, count, p, y] = row;
    const fail = (msg) => {
      throw Error("Line " + row.line + " · " + msg);
    };
    if (row.length !== 7) fail("Expected seven columns, including both rates.");
    if (month.startsWith("0000-") || !/^\d{4}-(0[1-9]|1[0-2])$/.test(month))
      fail("Enter a month as YYYY-MM.");
    const market = rawMarket.trim();
    if (!market) fail("Missing market. Supply the original market name.");
    if (!FORMAT.includes(market)) {
      if (/^1x2/i.test(market))
        fail("Unknown 1X2 market. Use 1X2_home, 1X2_draw or 1X2_away.");
      ignored++;
      continue;
    }
    const lo = roundUnits(a, "Line " + row.line + " · Lower endpoint"),
      hi = roundUnits(b, "Line " + row.line + " · Upper endpoint");
    if (lo % 1000 !== 0 || hi !== lo + 1000)
      fail("Use the original ten-point probability bands.");
    const key = month + "|" + market + "|" + lo;
    if (seen.has(key))
      fail(
        "Duplicate band in a month and market. Do not combine repeated snapshots.",
      );
    seen.add(key);
    if (!/^\d+$/.test(count) || Number(count) < 1 || Number(count) > 10000000)
      fail("Count must be a positive integer up to 10 million.");
    const n = Number(count),
      mean = roundUnits(p, "Line " + row.line + " · Mean prediction"),
      rate = roundUnits(y, "Line " + row.line + " · Observed rate");
    if (mean < lo || mean > hi)
      fail("The mean lies outside its original probability band.");
    const lowWins = Math.max(0, Math.ceil((n * (2 * rate - 1)) / 20000));
    const highWins = Math.min(n, Math.floor((n * (2 * rate + 1)) / 20000));
    if (highWins < lowWins)
      fail(
        "The count and rate do not imply a whole number of wins at four-decimal precision. Use the original CSV.",
      );
    if (market === FORMAT[0]) {
      eligible++;
      if (profiles) {
        if (!profiles.has(month)) profiles.set(month, []);
        profiles.get(month).push([lo, n, mean, rate].join(","));
      }
    }
    if (month <= LAST) history.add(month);
    // Never use an imported month to refit the published September adjustments.
    if (month <= "2026-09") continue;
    const destination = month <= LAST ? previous : series;
    if (!destination.has(month)) destination.set(month, new Map());
    const entry = destination.get(month);
    if (!entry.has(market)) entry.set(market, []);
    entry
      .get(market)
      .push({ bin: lo / 1000, lo, hi, n, mean, rate, lowWins, highWins });
  }
  if (!eligible)
    throw Error("No 1X2_home rows found. Use the pre-match monthly file.");
  const months = [];
  const replay = [];
  for (const [key, data] of [...previous].sort(([a], [b]) =>
    a.localeCompare(b),
  )) {
    if (data.has(FORMAT[0])) replay.push(summarizeMonth(key, data));
  }
  for (const [key, data] of [...series].sort(([a], [b]) =>
    a.localeCompare(b),
  )) {
    const rows = data.get(FORMAT[0]);
    if (!rows)
      throw Error(key + " has no home forecasts. Supply a complete month.");
    months.push(summarizeMonth(key, data));
  }
  // Keep signatures separate from exported results. Order and decimal spelling do not matter.
  if (profiles)
    for (const [month, rows] of profiles)
      profiles.set(month, rows.sort().join("|"));
  return { excludedMonths: [...history].sort(), months, replay, ignored };
}
function agg(rows) {
  const sum = (f) => rows.reduce((a, x) => a + f(x), 0);
  const n = sum((x) => x.n);
  if (!n) return null;
  const low = sum((x) => x.lowWins),
    high = sum((x) => x.highWins);
  const exp = sum((x) => x.n * x.mean) / 10000,
    obs = sum((x) => x.n * x.rate) / 10000;
  const upper = sum((x) => x.n * Math.min(x.mean + 0.5, x.hi)) / 10000;
  const lower = sum((x) => x.n * Math.max(x.mean - 0.5, x.lo)) / 10000;
  return {
    n,
    predicted: exp / n,
    observed: obs / n,
    winCounts: [low, high],
    gap: (obs - exp) / n,
    gapLow: (low - upper) / n,
    gapHigh: (high - lower) / n,
  };
}
function testShift(rows, units, denom) {
  const a = agg(rows);
  if (!a) return null;
  const d = units / 10000,
    share = a.n / denom;
  const cap = rows.some(
    (x) =>
      Math.min(x.hi, x.n * (x.mean + 0.5) - (x.n - 1) * x.lo) + units > 10000,
  );
  const gain = (g) => share * d * (2 * g - d);
  const lower = gain(a.gapLow),
    upper = gain(a.gapHigh);
  return {
    scope: a.n,
    observedMinusForecast: a.gap,
    threshold: d / 2,
    shift: d,
    mean: gain(a.gap),
    lower,
    upper: cap ? null : upper,
    capped: cap,
    verdict:
      lower > 1e-12
        ? "lower loss"
        : !cap && upper < -1e-12
          ? "higher loss"
          : "unclear",
  };
}
function jointCheck(group) {
  if (!FORMAT.every((k) => group.has(k))) return null;
  const stats = FORMAT.map((k) => agg(group.get(k)));
  const n = stats[0].n;
  const sum = (f) => stats.reduce((v, t) => v + f(t), 0);
  if (
    !stats.every((t) => t.n === n) ||
    sum((t) => t.winCounts[0]) > n ||
    sum((t) => t.winCounts[1]) < n
  )
    return null;
  const shifts = [0.0313, -0.01565, -0.01565];
  const bound = stats.reduce((s, r, i) => {
    const u = shifts[i];
    return s + (u * (2 * (u > 0 ? r.gapLow : r.gapHigh) - u)) / 3;
  }, 0);
  return {
    lower: bound,
    n,
    probabilityTotalsConsistent:
      Math.abs(sum((t) => t.predicted) - 1) <= 0.00015000001,
  };
}
function summarizeMonth(month, data) {
  const rows = data.get(FORMAT[0]),
    all = agg(rows),
    band = rows.filter((x) => x.bin === FOCUS);
  const wide = testShift(rows, GLOBAL, all.n),
    narrow = testShift(band, GLOBAL, all.n),
    larger = testShift(band, LOCAL, all.n);
  const outside = testShift(
    rows.filter((x) => x.bin !== FOCUS),
    GLOBAL,
    all.n,
  );
  const hasTargets = band.length !== 0;
  const joint = jointCheck(data);
  return {
    month,
    all,
    band: agg(band),
    bins: rows.length,
    bandChanges: rows
      .map((t) => ({ bin: t.bin, ...testShift([t], GLOBAL, t.n) }))
      .sort((a, b) => a.bin - b.bin),
    wide,
    narrow,
    larger,
    outside,
    joint,
    jointMismatch: data.size === FORMAT.length && !joint,
    historyOnly: month < "2027-01",
    insufficient: all.n < 200 || !hasTargets || band[0].n < 200,
  };
}
function hurdle(count, mean, shift, wins) {
  const n = Number(count),
    v = Number(mean),
    h = Number(shift);
  if (!/^[1-9]\d*$/.test(count) || n > 10000000)
    throw Error("Enter a count from 1 through 10 million.");
  if (!/^\d{1,2}(\.\d{1,2})?$/.test(mean) || v < 50 || v > 60)
    throw Error(
      "Use a mean in the 50–60% band, with at most two decimal places.",
    );
  if (![6.44, 3.22, 3.13].includes(h))
    throw Error("Choose one of the fixed increases.");
  if (wins !== "" && (!/^\d+$/.test(wins) || Number(wins) > n))
    throw Error(
      "Enter a whole number of wins between zero and the number of forecasts.",
    );
  const p = Math.round(v * 100),
    d = Math.round(h * 100);
  const low = Math.max(10000, 2 * p - 1),
    high = Math.min(12000, 2 * p + 1);
  const lo = Math.floor((n * (low + d)) / 20000) + 1,
    hi = Math.floor((n * (high + d)) / 20000) + 1;
  const stat = wins === "" ? null : Number(wins);
  const midpoint = (2 * p + d) / 20000;
  const gain =
    stat === null ? null : (d / 10000) * ((2 * stat) / n - 2 * midpoint);
  return {
    n,
    lo,
    hi,
    stat,
    midpoint,
    gain,
    strong: stat !== null && stat >= hi,
    weak: stat !== null && stat * 20000 < n * (low + d),
  };
}
