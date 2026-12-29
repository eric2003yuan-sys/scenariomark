"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const doc = (f) =>
  fs.readFileSync(path.join(__dirname, "..", "docs", f), "utf8");
const web = (f) => fs.readFileSync(path.join(__dirname, f), "utf8");
const trial = Function(
  web("delimited.js") + "\n" + web("trial-math.js") + "\nreturn ForecastTrial;",
)();
const { markets, football, matchHeader, firstHeader, nativeHeader } = trial;
const close = (a, b) =>
  assert.ok(Math.abs(a - b) < 1e-11, String(a) + " != " + String(b));
const sample = doc("market-log.csv"),
  ledger = doc("market-example.json");
const test = markets(sample, ledger);
assert.deepEqual(
  [
    test.rows,
    test.eligible,
    test.summary.n,
    test.summary.paired,
    test.summary.helped,
    test.summary.hurt,
  ],
  [12, 7, 4, 3, 1, 2],
);
close(test.summary.loss, 0.256875);
close(test.summary.saved, -0.10666666666666667);
assert.deepEqual(
  test.excluded.map((x) => x.reason),
  [
    "At or after cutoff",
    "Unresolved",
    "Cancelled",
    "Fractional resolution",
    "No matching market",
  ],
);
assert.equal(markets(sample, ledger, 24).summary.paired, 1);
assert.equal(markets(sample, ledger, 168).summary.saved, null);
assert.throws(() => markets(sample, ledger, -1));
assert.throws(() => markets(sample, ledger.slice(0, 10)), /JSON/);
assert.throws(() => markets(sample, "[]"), /market/);
const row = (t, p, id = "m") => id + "," + t + "," + p;
const log = (...rs) => [firstHeader, ...rs].join("\n");
const created = "2025-01-01T00:00:00Z",
  early = "2025-01-02T00:00:00Z",
  lead = "2025-01-03T00:00:00Z",
  stop = "2025-01-04T00:00:00Z";
const raw = {
  id: "m",
  outcomeType: "BINARY",
  isResolved: true,
  resolution: "YES",
  createdTime: Date.parse(created),
  closeTime: Date.parse(stop),
  resolutionTime: Date.parse(stop) + 3600000,
};
const json = JSON.stringify(raw);
const csv = log(
  row(stop, 0.99),
  row(early, 0.45),
  row(lead, 0.8),
  row(created, 0.15),
  row("2024-12-31T23:59:59Z", 0.1),
);
const check = markets(csv, json, 24);
assert.equal(check.items[0].first, 0.15);
assert.equal(check.items[0].last, 0.8);
assert.equal(check.items[0].n, 3);
assert.equal(check.excluded[1].reason, "Before creation");
close(check.summary.saved, 0.85 ** 2 - 0.2 ** 2);
const firstOnly = markets(log(row(early, 0)), json);
assert.equal(firstOnly.summary.saved, null);
assert.equal(firstOnly.summary.loss, 1);
assert.equal(markets(log(row(early, 1)), json).summary.loss, 0);
const revisions = markets(log(row(lead, 0.1), row(early, 0.1)), json);
assert.equal(revisions.summary.saved, 0);
assert.equal(revisions.summary.hurt, 0);
for (const [override, why] of [
  [{ outcomeType: "POLL" }, "Not binary"],
  [{ resolution: "PROB" }, "Unsupported resolution"],
  [{ closeTime: null }, "Missing or invalid market time"],
  [{ resolutionTime: Date.parse(created) }, "Market time conflict"],
  [{ resolutionTime: Date.parse(early) }, "At or after cutoff"],
  [{ createdTime: 1 }, "Missing or invalid market time"],
]) {
  const x = markets(
    log(row(early, 0.8)),
    JSON.stringify({ ...raw, ...override }),
  );
  assert.equal(x.excluded[0].reason, why);
  assert.equal(x.summary.loss, null);
}
assert.throws(() => markets(csv, JSON.stringify([raw, raw])), /Duplicate/);
assert.throws(
  () => markets(log(row(early, 1), row(early.replace("Z", ".000Z"), 0)), json),
  /Duplicate/,
);
for (const p of [
  "",
  " 0",
  "1e-1",
  "-0.2",
  "yes",
  "1.1",
  "532",
  "Infinity",
  "null",
  "33%",
]) {
  assert.throws(() => markets(log(row(early, p)), json), /p_yes/);
}
for (const t of [
  "2023-02-29T11:00:00Z",
  "2025-01-01",
  "2025-01-01T01:00:00",
  "2025-01-01T01:00:00+02:00",
  "2025-01-01T24:00:00Z",
]) {
  assert.throws(() => markets(log(row(t, 0.6)), json), /forecasted_at/);
}
assert.equal(
  markets(
    log(row(early, 1, "__proto__")),
    JSON.stringify({ ...raw, id: "__proto__" }),
  ).summary.n,
  1,
);
assert.equal(markets(log(row(early, 0.5, "other")), json).unmatched, 1);
assert.equal(markets(csv.replaceAll(",", "\t"), json).summary.n, 1);

const x = doc("football.csv");
assert.throws(() => football(x), /rounding|rounded/);
const f = football(x, true);
assert.equal(f.summary.n, 380);
assert.equal(f.periods.length, 10);
assert.equal(f.summary.scaled, 74);
assert.equal(f.summary.hurt, 217);
close(f.summary.loss, 0.191924629401427);
close(f.summary.trial, 0.192344483530282);
close(f.summary.rps, 0.200279691414199);
close(
  f.summary.parts.reduce((a, p) => a + p.contribution, 0),
  f.summary.loss,
);
assert.deepEqual(
  f.summary.parts.map((p) => p.count),
  [109, 87, 184],
);
assert.equal(f.periods.filter((p) => p.saved > 0).length, 4);
const match = (t = "2025-04-01", p = "0.2,0.3,0.5", result = "1") =>
  matchHeader + "\na," + t + "," + p + "," + result;
const row1 = football(match()).summary;
close(row1.loss, (0.04 + 0.09 + 0.25) / 3);
close(row1.rps, (0.04 + 0.25) / 2);
close(
  football(match(undefined, undefined, "X")).summary.rps,
  (0.04 + 0.25) / 2,
);
const native =
  nativeHeader +
  "\n1,2025-01-02T00:00:00.000Z,League,l,Test,H,A,2,0,1,0.5,0.3,0.2,0,0,1,true,v1,ref";
assert.equal(football(native).summary.loss, row1.loss);
assert.throws(() => football(native.replace("2,0,1", "1,1,1")), /disagrees/);
assert.throws(() => football(native.replace("2,0,1", ",0,1")), /Missing/);
assert.throws(() => football(match("2025-02-29")), /date/);
assert.throws(() => football(match(undefined, ".2,.3,.51"), true), /rounding/);
assert.throws(() => football(match(undefined, ".2,.3,")), /probabilities/);
assert.throws(() => football(match(undefined, undefined, "0")), /Result/);
assert.throws(
  () => football(match() + "\na,2025-04-02,.2,.3,.5,2"),
  /Duplicate/,
);
assert.equal(football(match().replace("a,", '"a,b",')).items[0].id, "a,b");
assert.equal(football(match().replaceAll(",", "\t")).summary.n, 1);
assert.equal(football(match(undefined, ".2,.3,.5001"), true).summary.scaled, 1);
assert.throws(() => football(matchHeader + "\n"), /records/);
console.log(
  "Manifold eligibility, time boundaries, revision pairing, football scoring and invalid inputs passed.",
);
