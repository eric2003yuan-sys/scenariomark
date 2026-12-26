"use strict";
const $ = (id) => document.getElementById(id);
const scores = JSON.parse($("data").textContent);
const keys = ["full", "window", "agreed", "time_agreed", "official", "no_alias"];
let zh = location.hash === "#zh",
  current = 2;
const t = (en, cn) => (zh ? cn : en);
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
          t(" matches", " 场") +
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
  document.documentElement.lang = zh ? "zh-CN" : "en";
  document.querySelectorAll("[data-cn]").forEach((n) => {
    if (!n.dataset.en) n.dataset.en = n.textContent;
    n.textContent = t(n.dataset.en, n.dataset.cn);
  });
  $("lang").textContent = t("中文", "English");
  $("use").hash = zh ? "zh" : "";
  $("cards").innerHTML =
    card(
      "full",
      t("Entire archives", "各自全部记录"),
      t(
        "Different dates and fixtures. Football Analytics scores lower.",
        "两家的时间和赛事范围不同，Football Analytics 分数更低。",
      ),
    ) +
    card(
      "agreed",
      t("Shared matches", "双方都预测的同一批比赛"),
      t(
        "One conflicting result excluded. FUTLO scores lower.",
        "排除一场比分冲突后，FUTLO 分数更低。",
      ),
    );
  const labels = t(
    ["All", "Same dates", "Same matches", "Same kickoff", "Club result", "No alias table"],
    ["各自全部", "限定日期", "相同比赛", "开球时刻相同", "官方赛果复核", "不用手工别名"],
  );
  const notes = t(
    [
      "Football Analytics covers June 7 to December 22, 2026. FUTLO covers November 8 to December 9. These are each archive’s own figures.",
      "November 26 to December 9, 2026, inclusive, UTC. The order has already reversed. The two archives still cover different fixtures.",
      "Of 216 shared fixtures, 215 have matching results. They cover 86.3% and 44.5% respectively of each archive in this window.",
      "One kickoff is listed as 15:00 and 16:35 UTC. Excluding it leaves 214 matches. Kickoff time is different from forecast issue time.",
      "Include the disputed fixture and use the official 0–5 for both archives. The ordering remains reversed.",
      "Keep basic name normalization, omit the manual club alias table and exclude conflicting results. Only 105 matches remain. Sensitivity check only.",
    ],
    [
      "Football Analytics 覆盖 2026 年 6 月 7 日至 12 月 22 日，FUTLO 覆盖 11 月 8 日至 12 月 9 日。此处复现双方公布的数值。",
      "统一到 2026 年 11 月 26 日至 12 月 9 日（UTC，含首尾）。这时分数顺序已经反转，但双方仍有不同比赛。",
      "双方都覆盖 216 场。排除一场比分冲突后，215 场分别占两家同期场次的 86.3% 和 44.5%。",
      "一场开球时间分别记为 15:00 和 16:35 UTC。再排除这场，保留 214 场。开球时间不能替代预测发出时间。",
      "恢复争议场次，双方均按官方 0∶5 试算，216 场的分数顺序不变。",
      "只做基础名称规范化，不用手工队名表，排除比分不一致的记录。剩余 105 场，仅用于敏感性检查。",
    ],
  );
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
      t("First minus second", "前者减后者"),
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
$("lang").onclick = () => {
  location.hash = zh ? "en" : "zh";
};
window.addEventListener("hashchange", () => {
  zh = location.hash === "#zh";
  render();
});
render();
