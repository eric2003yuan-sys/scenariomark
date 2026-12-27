"use strict";

// The denominator must come from an independent source, never from the band sums.
const COUNT_HEADER = "month,expected_n";
function readExpected(value) {
  const raw = value.trim();
  if (!/^[1-9]\d*$/.test(raw) || !Number.isSafeInteger(Number(raw)))
    throw Error("Use a positive whole number with digits only.");
  return Number(raw);
}

function parseCounts(text) {
  if (text.length > 5000000) throw Error("Choose a totals file under 5 MB.");
  const src = text.replace(/^\uFEFF/, "").replace(/^ +$/gm, "");
  const first = src.split(/\r\n?|\n/).find((line) => line.length);
  const lines = parseDelimited(
    src,
    COUNT_HEADER,
    first?.includes("\t") ? "\t" : ",",
    "Totals",
  );
  if (!lines.length) throw Error("Add one monthly count below the header.");
  const counts = new Map();
  for (const row of lines) {
    try {
      if (row.length !== 2) throw Error("Expected month and expected_n.");
      const month = row[0].trim();
      if (!/^(?!0000)\d{4}-(0[1-9]|1[0-2])$/.test(month))
        throw Error("Use a month such as 2027-01.");
      if (counts.has(month))
        throw Error("Duplicate month. Keep just one source total per month.");
      counts.set(month, readExpected(row[1]));
    } catch (error) {
      throw Error("Totals line " + row.line + " · " + error.message);
    }
  }
  return counts;
}

// No reference is different from an incomplete one. An explicit but incomplete
// reference holds only the unmatched months. Never infer missing rows as zeros.
function compareCounts(display, counts, later) {
  const imported = new Map(display.map((m) => [m.month, m.all.n]));
  const rows = [];
  const excluded = [];
  for (const month of [
    ...new Set([...imported.keys(), ...(counts?.keys() || [])]),
  ].sort()) {
    if (month <= (later ? LAST : "2026-09")) {
      excluded.push(month);
      continue;
    }
    const actual = imported.get(month) ?? null;
    const expected = counts?.get(month) ?? null;
    const difference =
      actual === null || expected === null ? null : actual - expected;
    let status;
    if (!counts) status = "unchecked";
    else if (actual === null) status = "missing_data";
    else if (expected === null) status = "missing_total";
    else if (difference < 0) status = "short";
    else if (difference > 0) status = "extra";
    else status = "matched";
    const hold = status !== "matched" && status !== "unchecked";
    rows.push({ month, actual, expected, difference, status, hold });
  }
  const held = rows.filter((r) => r.hold).map((r) => r.month);
  return {
    status: !counts ? "unchecked" : held.length ? "hold" : "matched",
    rows,
    held,
    excluded,
  };
}
