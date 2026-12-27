// The Last Shelf · guardians · SPDX-License-Identifier: AGPL-3.0-or-later
let ORDER = "mes",
  BOARD = null;
const n = num;
const gb = (x) => formatBytes(1e9 * x);
function render() {
  if (!BOARD) return;
  $("#guardian-count").textContent = n(BOARD.personas);
  $("#total-kept").textContent = gb(
    Math.max(
      BOARD.gb_total,
      BOARD.guardianes.reduce((a, g) => a + g.gb, 0),
    ),
  );
  $("#rescued-count").textContent = n(BOARD.rescatados_total);
  const rows = BOARD.guardianes;
  $("#board").innerHTML = rows.length
    ? `<table><thead><tr><th></th><th>${esc(t("column.guardian"))}</th><th>${esc(t("column.points"))}</th><th class="optional">${esc(t("column.stored"))}</th><th class="optional">${esc(t("column.rescues"))}</th><th>${esc(t("column.streak"))}</th></tr></thead><tbody>` +
      rows
        .map(
          (
            g,
            i,
          ) => `<tr><td class="rank">${i + 1}</td><td class="who"><b>${esc(g.apodo)}</b><br>${(g.insignias || []).map((k) => `<span class="tag ${k.startsWith("rescued") ? "good" : ""}">${esc(t("badge." + k))}</span>`).join("")}</td>
      <td>${n(ORDER === "total" ? g.puntos_total : g.puntos_mes)}</td><td class="optional">${gb(g.gb)}</td><td class="optional">${n(g.rescatados)}</td><td>${esc(t("days", { n: g.racha }))}</td></tr>`,
        )
        .join("") +
      "</tbody></table>"
    : `<div class="empty">${esc(t("empty"))}</div>`;
}
async function load() {
  try {
    BOARD = await (await fetch(API + "/api/c/guardians?orden=" + ORDER)).json();
  } catch (_) {
    BOARD = { guardianes: [], personas: 0, gb_total: 0, rescatados_total: 0 };
  }
  render();
}
$("#board-tabs").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-o]");
  if (!b) return;
  ORDER = b.dataset.o;
  document.querySelectorAll("#board-tabs button").forEach((x) => x.classList.toggle("on", x === b));
  load();
});
startLanguage(render);
load();
