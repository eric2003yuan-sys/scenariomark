"use strict";
const fs = require("node:fs"),
  assert = require("node:assert/strict"),
  vm = require("node:vm"),
  path = require("node:path");
const read = (file) => fs.readFileSync(path.join(__dirname, file), "utf8");
const lib = vm.runInNewContext(
  read("delimited.js") +
    "\n" +
    read("forward-math.js") +
    "\n" +
    read("forward-counts.js") +
    "\n({parseHome,hurdle,HEADER,compareCounts,parseCounts,readExpected})",
  Object.create(null),
);
const parse = lib.parseHome,
  head = lib.HEADER + "\n";
const orig = read("../examples/home-win/monthly.csv");
const seed = JSON.parse(
  read("../docs/forward.html")
    .split('<script type="application/json" id="data">')[1]
    .split("</script>")[0],
);
const { pre: fixture, joint } = seed;
assert.equal(seed.original, orig);
const published = parse(orig);
assert.deepEqual(
  Array.from(published.replay, (r) => r.month),
  ["2026-10", "2026-11"],
);
assert.equal(published.replay[0].band.winCounts[0], 1227);
assert.equal(published.replay[0].all.n, 16365);
assert.equal(published.replay[1].all.n, 7413);
assert.equal(published.replay[0].larger.verdict, "higher loss");
assert.equal(published.replay[1].larger.verdict, "lower loss");
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-11, [a, b]);
assert.equal(parse(orig).months.length, 0);
assert.equal(parse(orig).excludedMonths.length, 3);
for (const [m, k] of [
  ["10", "oct"],
  ["11", "nov"],
]) {
  // Route the historical table through the new-batch importer on a test-only alias for the date.
  const x = parse(orig.replaceAll("2026-" + m, "2027-" + m)).months[0],
    q = fixture.policy[k];
  assert.equal(x.all.n, q.broad.n);
  near(x.wide.mean, q.broad.gain);
  near(x.outside.observedMinusForecast, fixture.focus[k].target.rest);
  near(x.outside.threshold, 0.01565);
  const adverse = x.bandChanges.filter((t) => t.verdict === "higher loss");
  assert.equal(
    adverse.reduce((s, t) => s + t.scope, 0),
    k === "nov" ? 3590 : 249,
  );
  near(
    x.bandChanges.reduce((s, t) => s + t.scope * t.mean, 0) / x.all.n,
    x.wide.mean,
  );
  near(x.outside.mean, q.broad.gain - q.pooled_local.gain);
  near(x.wide.lower, q.broad.low);
  near(x.wide.upper, q.broad.high);
  near(x.narrow.mean, q.pooled_local.gain);
  near(x.larger.mean, q.local.gain);
  near(x.joint.lower, joint[k].equal.preclip_min);
  assert.equal(x.joint.probabilityTotalsConsistent, true);
  assert.equal(x.wide.capped, false);
  assert.equal(x.historyOnly, false);
}
const demo = parse(read("../examples/home-win/synthetic.csv")).months;
const appended = parse(
  orig.trimEnd() + "\n" + seed.demo.split("\n").slice(1).join("\n"),
);
assert.deepEqual(appended.months, demo);
assert.deepEqual(appended.replay, published.replay);
assert.equal(demo.length, 2);
assert.equal(demo[1].wide.verdict, "higher loss");
assert.equal(demo[0].larger.verdict, "higher loss");
assert.equal(demo[1].outside.verdict, "higher loss");
assert.equal(demo[1].narrow.verdict, "lower loss");
const line = "2027-01,1X2_home,0.5,0.6,100,0.53,0.50";
for (const v of [
  line + "\n" + line,
  line.replace("0.50", "0.5078"),
  line.replace(",0.53,", ",0.63,"),
  line.replace("0.6,", "0.7,"),
  line.replace("2027-01", "2027-13"),
  line.replace("100", "0"),
  line.replace("0.53", ""),
  line.replace("0.53", "53%"),
])
  assert.throws(() => parse(head + v));
assert.equal(
  parse(head + "2026-12,1X2_home,0.9,1,100,0.95,0.99").months[0].wide.capped,
  true,
);
assert.equal(
  parse(head + "2026-12,1X2_home,0.9,1,1,0.9094,1").months[0].wide.capped,
  false,
);
assert.equal(
  parse(head + "2026-12,1X2_home,0.9,1,10,0.98,1").months[0].wide.upper,
  null,
);
assert.equal(
  parse(head + "2026-12,1X2_home,0.9,1,10,0.98,1").months[0].historyOnly,
  true,
);
assert.equal(parse(head + line).months[0].joint, null);
assert.equal(parse(head + line).months[0].outside, null);
assert.equal(parse(head + line).months[0].insufficient, true);
assert.equal(parse((head + line).replaceAll(",", "\t")).months[0].all.n, 100);
assert.equal(lib.hurdle("2177", "54.07", "3.13", "1227").lo, 1212);
assert.equal(lib.hurdle("2177", "54.07", "6.44", "1227").lo, 1248);
assert.equal(lib.hurdle("2177", "54.07", "6.44", "1227").hi, 1248);
assert.equal(lib.hurdle("1097", "54.52", "6.44", "670").lo, 634);
assert.equal(lib.hurdle("10000", "51", "6.44", "5422").weak, false);
assert.equal(lib.hurdle("10000", "51", "6.44", "5422").strong, false);
assert.throws(() => lib.hurdle("100", "51", "6.44", "102"));
console.log(
  "Browser engine and independent historic replay agree. File validation, timing, clipping and break-even tests passed.",
);

// A malformed market must never reverse the conclusion by silently dropping 3,000 rows.
const focus = "2027-01,1X2_home,0.5,0.6,1000,0.54,0.60";
const outside = "2027-01,1X2_home,0.4,0.5,3000,0.44,0.40";
const batch = head + focus + "\n";
const clean = parse(batch + outside).months[0];
assert.equal(clean.wide.verdict, "higher loss");
assert.equal(clean.narrow.verdict, "lower loss");
for (const bad of ["", "  ", "1X2_hom"]) {
  assert.throws(
    () => parse(batch + outside.replace("1X2_home", bad)),
    /Line 3/,
  );
}
const padded = outside.replace("1X2_home", " 1X2_home ");
assert.deepEqual(parse(batch + padded).months[0], clean);
assert.throws(() => parse(batch + padded + "\n" + outside), /Duplicate/);
const left = new Map(),
  right = new Map();
parse(batch + outside, left);
parse(head + padded + "\n" + focus.replace("0.54", "0.5400"), right);
assert.ok(left.has("2027-01"));
assert.equal(left.get("2027-01"), right.get("2027-01"));
console.log("Next-month row retention and normalization passed.");

// These synthetic inputs differ by a whole 3,000-match band. Both are valid CSVs.
const check = (data, reference, later = true) =>
  lib.compareCounts(
    data,
    reference === null ? null : lib.parseCounts(reference),
    later,
  );
const control = "month,expected_n\n";
const complete = parse(seed.complete).months;
const incomplete = parse(seed.missing).months;
assert.equal(complete[0].wide.verdict, "higher loss");
assert.equal(incomplete[0].wide.verdict, "lower loss");
assert.equal(check(incomplete, null).status, "unchecked");
const short = check(incomplete, seed.totals);
assert.equal(short.rows[0].difference, -3000);
assert.equal(short.rows[0].hold, true);
assert.equal(short.rows[0].status, "short");
assert.equal(check(complete, seed.totals).status, "matched");
const extra = check(complete, control + "2027-01,2000");
assert.equal(extra.rows[0].difference, 3000);
assert.equal(extra.rows[0].status, "extra");
const missing = check(incomplete, control + "2027-01,2000\n2027-02,130");
assert.equal(missing.rows[1].status, "missing_data");
assert.equal(missing.rows[1].actual, null);
assert.equal(missing.status, "hold");
const skipped = check(
  demo,
  control + "2026-09,14463\n2026-10,16365\n2027-01,3000",
);
assert.deepEqual([...skipped.excluded], ["2026-09", "2026-10"]);
assert.equal(skipped.rows[1].status, "missing_total");
assert.equal(skipped.rows[0].status, "matched");
assert.equal(
  check(demo, control + "2027-02,3000\n2027-01,3000").status,
  "matched",
);
assert.equal(
  check(demo, "\ufeffmonth\texpected_n\r\n2027-02\t3000\r\n2027-01\t3000")
    .status,
  "matched",
);
assert.equal(
  check(published.replay, control + "2026-10,16365\n2026-11,7413", false)
    .status,
  "matched",
);
for (const bad of [
  "",
  control,
  head + focus,
  control + "2027-01,3000\n2027-01,3000",
  control + "2027-01,3000\n2027-01,20",
  control + "2027-13,320",
  control + "2027-01,",
  control + "2027-01,100,200",
  control + "0000-01,40",
]) {
  assert.throws(() => lib.parseCounts(bad));
}
for (const raw of [
  "",
  "1.0",
  "0",
  "-1",
  "12 34",
  "1,000",
  "3e3",
  "9007199254740992",
  "2.7",
  "NaN",
  "Infinity",
]) {
  assert.throws(() => lib.readExpected(raw));
}
const subtle = parse(head + "2027-01,1X2_home,0.5,0.6,201,0.5068,0.5224")
  .months[0];
assert.equal(subtle.wide.verdict, "higher loss");
assert.ok(subtle.wide.mean < 0 && Math.abs(subtle.wide.mean) < 0.000005);
const boundary = parse(head + "2027-01,1X2_home,0.5,0.6,20000,0.5343,0.5500")
  .months[0];
assert.equal(boundary.wide.verdict, "unclear");
console.log(
  "Independent totals, complete omissions, month alignment, precision and invalid totals passed.",
);
