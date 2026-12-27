"use strict";
const headerBands =
  "month,market,bin_low,bin_high,n,mean_predicted,observed_rate";
const headerEvents = "event_id,month,market,probability,outcome";
function summarizeBands(sources) {
  const unique = new Set(),
    months = new Map(),
    buckets = new Map(),
    types = new Set();
  let empty = 0,
    events = 0,
    total = 0;
  const fail = (where, message) => {
    throw Error(where + " · " + message);
  };
  function number(value, where) {
    if (
      typeof value !== "number" &&
      (typeof value !== "string" || !/^(?:\d+(?:\.\d*)?|\.\d+)%?$/.test(value))
    )
      fail(where, "Use a decimal between 0 and 1 or a percentage such as 55%.");
    const v =
      typeof value === "string" && value.endsWith("%")
        ? Number(value.slice(0, -1)) / 100
        : Number(value);
    if (!(v >= 0 && v <= 1))
      fail(where, "Probability outside 0–1. Use 55% or 0.55.");
    return Math.round(v * 1e12) / 1e12;
  }
  function label(s, where) {
    if (
      typeof s !== "string" ||
      !s.trim() ||
      s.trim() !== s ||
      s.length > 120 ||
      /[\p{C}\p{Zl}\p{Zp}]/u.test(s)
    )
      fail(where, "Expected a non-empty name or ID of at most 120 characters.");
    return s;
  }
  function row(month, market, lo, hi, n, p, y, where, allowRepeat = false) {
    if (typeof month !== "string" || !/^\d{4}-(0[1-9]|1[0-2])$/.test(month))
      fail(where, "Use YYYY-MM for month.");
    label(market, where);
    lo = number(lo, where);
    hi = number(hi, where);
    if (lo >= hi) fail(where, "A band needs two increasing endpoints.");
    if (typeof n === "string" && /^\d+$/.test(n)) n = Number(n);
    if (!Number.isSafeInteger(n) || n < 0 || !Number.isSafeInteger(total + n))
      fail(
        where,
        "Count must be a non-negative whole number within the safe integer range.",
      );
    total += n;
    const key = JSON.stringify([market, month, lo, hi]),
      period = JSON.stringify([market, month]);
    let item = buckets.get(key);
    if (item && !allowRepeat)
      fail(
        where,
        "Duplicate market, month and band. Keep only one summary for each.",
      );
    if (!item) {
      const items = months.get(period) || [];
      if (items.some((r) => lo < r.hi && hi > r.lo))
        fail(where, "Overlapping bands in a single market and month.");
      item = { market, month, lo, hi, n: 0, sum: 0, observed: 0 };
      items.push(item);
      months.set(period, items);
      buckets.set(key, item);
    }
    if (!n) {
      if (y !== null && y !== "" && y !== undefined)
        fail(where, "Leave the observed rate blank when there are no events.");
      empty++;
      return;
    }
    p = p == null || p === "" ? null : number(p, where);
    y = number(y, where);
    if (p !== null && (p < lo || p > hi))
      fail(where, "The mean forecast falls outside its probability band.");
    item.n += n;
    item.observed += y * n;
    item.sum = p === null || item.sum === null ? null : item.sum + p * n;
  }
  for (const [file, raw] of sources.entries()) {
    const text = raw.replace(/^\uFEFF/, "").replace(/^(?:[ \t]*\r?\n)+/, ""),
      part = "Input " + (file + 1);
    if (/^\s*[\[{]/.test(text)) {
      types.add("scorecard");
      let decoded;
      try {
        decoded = JSON.parse(text);
      } catch {
        fail(
          part,
          "Invalid JSON. Select a monthly scorecard or a list of scorecards.",
        );
      }
      for (const doc of Array.isArray(decoded) ? decoded : [decoded]) {
        if (
          !Array.isArray(doc?.calibration_buckets) ||
          !doc.calibration_buckets.length
        )
          fail(part, "Expected month and calibration_buckets.");
        let count = 0;
        doc.calibration_buckets.forEach((b, i) => {
          const where = part + " / bucket " + (i + 1);
          if (!b || !Number.isSafeInteger(b.count))
            fail(where, "Expected an integer count.");
          row(
            doc.month,
            doc.market ?? "All events",
            b.bucket_lo,
            b.bucket_hi,
            b.count,
            b.mean_predicted,
            b.actual_rate,
            where,
          );
          count += b.count;
        });
        if (doc.count != null && doc.count !== count)
          fail(
            part,
            "The monthly count differs from the sum of bucket counts.",
          );
      }
    } else {
      const first = text.split(/\r\n?|\n/, 1)[0],
        sep = first.includes("\t") ? "\t" : ",";
      const header = first.split(sep).join(",");
      if (header !== headerBands && header !== headerEvents)
        fail(
          part,
          "Use the header from either CSV template, including all columns in order.",
        );
      types.add(header === headerEvents ? "events" : "bins");
      const records = parseDelimited(text, header, sep, part);
      if (!records.length) fail(part, "Add a data row below the header.");
      for (const fields of records) {
        const where = part + " / line " + fields.line;
        if (fields.length !== header.split(",").length)
          fail(where, "Wrong column count.");
        if (header === headerEvents) {
          const [id, month, market, value, result] = fields;
          const key = JSON.stringify([market, label(id, where)]);
          if (unique.has(key))
            fail(
              where,
              "Repeated event ID in the same market. Keep one forecast per event.",
            );
          unique.add(key);
          if (!["0", "1"].includes(result))
            fail(
              where,
              "Resolved outcomes must be 0 or 1. Remove pending events.",
            );
          const p = number(value, where),
            low = Math.min(9, Math.floor(p * 10));
          row(
            month,
            market,
            low / 10,
            (low + 1) / 10,
            1,
            p,
            Number(result),
            where,
            true,
          );
          events++;
        } else row(...fields, where);
      }
    }
  }
  if (types.size > 1)
    throw Error(
      "Use only one input format at a time to avoid double-counting.",
    );
  if (!total) throw Error("No non-empty probability bands to inspect.");
  const data = [...buckets.values()]
    .filter((r) => r.n)
    .map(({ month, market, lo, hi, n, sum, observed }) => ({
      month,
      market,
      lo,
      hi,
      n,
      predicted: sum === null ? null : sum / n,
      observed: observed / n,
    }))
    .sort((a, b) => a.month.localeCompare(b.month) || a.lo - b.lo);
  return { data, empty, events, format: [...types][0] };
}
function groupBands(rows) {
  const n = rows.reduce((s, r) => s + r.n, 0);
  if (!n) throw Error("Select a nonempty band.");
  const avg = (f) => rows.reduce((s, x) => s + f(x) * x.n, 0) / n;
  const mean = rows.every((x) => x.predicted !== null)
    ? avg((x) => x.predicted)
    : null;
  const rate = avg((x) => x.observed);
  return {
    n,
    mean,
    rate,
    gapLow: rate - avg((x) => x.predicted ?? x.hi),
    gapHigh: rate - avg((x) => x.predicted ?? x.lo),
    months: rows.length,
  };
}
