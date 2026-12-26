"use strict";

const $ = (id) => document.getElementById(id);
const scores = JSON.parse($("data").textContent);
const keys = ["full", "window", "agreed", "time_agreed", "official", "no_alias"];
let current = 2;
function card(id, title, caption) {
  const c = scores[id];
  return (
    '<section class="panel"><h2>' +
    title +
    "</h2><p>" +
    caption +
    "</p>" +
    ["fa", "futlo"]
      .map(
        (k, i) =>
          '<div class="score"><span>' +
          (i ? "FUTLO" : "Football Analytics") +
          " · " +
          c[k].n.toLocaleString("en-US") +
          " matches" +
          "</span><strong>" +
          c[k].brier_sum_raw.toFixed(4) +
          '</strong><div class="track"><b style="width:' +
          (100 * c[k].brier_sum_raw) / 0.7 +
          '%"></b></div></div>',
      )
      .join("") +
    "</section>"
  );
}
function render() {
  $("cards").innerHTML =
    card(
      "full",
      "Entire archives",
      "Different dates and fixtures. Football Analytics scores lower.",
    ) + card("agreed", "Shared matches", "One conflicting result excluded. FUTLO scores lower.");
  const labels = [
    "All",
    "Same dates",
    "Same matches",
    "Same kickoff",
    "Club result",
    "No alias table",
  ];
  const notes = [
    "Football Analytics covers June 7 to December 22, 2026. FUTLO covers November 8 to December 9. These are each archive’s own figures.",
    "November 26 to December 9, 2026, inclusive, UTC. The order has already reversed. The two archives still cover different fixtures.",
    "Of 216 shared fixtures, 215 have matching results. They cover 86.3% and 44.5% respectively of each archive in this window.",
    "One kickoff is listed as 15:00 and 16:35 UTC. Excluding it leaves 214 matches. Kickoff time is different from forecast issue time.",
    "Include the disputed fixture and use the official 0–5 for both archives. The ordering remains reversed.",
    "Keep basic name normalization, omit the manual club alias table and exclude conflicting results. Only 105 matches remain. Sensitivity check only.",
  ];
  function select(i) {
    current = i;
    const s = scores[keys[i]],
      a = s.fa.brier_sum_raw,
      b = s.futlo.brier_sum_raw;
    Array.from($("buttons").children).forEach((btn, j) =>
      btn.setAttribute("aria-pressed", String(i === j)),
    );
    $("values").innerHTML = [
      "Football Analytics · " + s.fa.n,
      "FUTLO · " + s.futlo.n,
      "First minus second",
    ]
      .map(
        (label, j) =>
          "<div><span>" +
          label +
          "</span><strong>" +
          (j === 2 && a > b ? "+" : "") +
          [a, b, a - b][j].toFixed(4) +
          "</strong></div>",
      )
      .join("");
    $("explain").textContent = notes[i];
  }
  $("buttons").replaceChildren();
  labels.forEach((v, i) => {
    const b = document.createElement("button");
    b.textContent = v;
    b.onclick = () => select(i);
    $("buttons").append(b);
  });
  select(current);
}
render();
