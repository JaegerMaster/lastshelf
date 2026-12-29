// The Last Shelf · landing · SPDX-License-Identifier: AGPL-3.0-or-later
// these sections moved to pages of their own
const MOVED = { "#shelf": "map/#shelf", "#give": "preserve/", "#download": "setup/#download", "#how": "setup/" };
if (MOVED[location.hash]) location.replace(MOVED[location.hash]);

let PRESERVATION = null,
  INFO = null,
  GUARDIANS = [];

function render() {
  $("#q").placeholder = t("placeholder");
  $("#q").setAttribute("aria-label", t("placeholder"));
  $("#space").setAttribute("aria-label", t("space"));
  if (PRESERVATION) renderPreservation();
  renderGuardians();
  if (INFO) {
    renderWallets(INFO.apoyo || []);
    renderAccounts(INFO.transparencia);
  }
}

/* ---------------------------------------------------------------- how many people share each torrent */
// The catalog names its groups in Spanish: cero = nobody, uno = 1 person, riesgo = 2-3, pocos = 4-10, bien = more.

const fewSharers = ({ grupos }) => grupos.cero.torrents + grupos.uno.torrents + grupos.riesgo.torrents;

function headlineFigures(today) {
  // the first day counted with as many checks as today: earlier ones can't be compared
  const before = (PRESERVATION.historia || []).find(
    (day) => day.muestras && day.muestras === today.muestras && day.fecha < today.fecha,
  );
  let few = t("stats.few");
  if (before) {
    const day = new Date(before.fecha + "T12:00").toLocaleDateString(LANG, { day: "numeric", month: "long" });
    few += " " + t("stats.before", { d: day, a: num(fewSharers(before)) });
  }
  const figures = [
    [Math.round((100 * today.grupos.uno.torrents) / today.torrents) + "%", t("stats.one")],
    [num(fewSharers(today)), few],
  ];
  const kept = today.ayuda;
  if (kept?.libros) figures.push([num(kept.libros), t("stats.books", { p: num(kept.personas) })]);
  return figures.map(([value, label]) => `<div><b>${value}</b><span>${esc(label)}</span></div>`).join("");
}

/** Whole percentages that always add up to 100: what is lost by rounding down goes to the largest remainders. */
function percentages(counts) {
  const total = counts.reduce((a, b) => a + b, 0);
  const exact = counts.map((count) => (100 * count) / total);
  const whole = exact.map(Math.floor);
  const missing = 100 - whole.reduce((a, b) => a + b, 0);
  exact
    .map((value, i) => [value - whole[i], i])
    .sort((a, b) => b[0] - a[0])
    .slice(0, missing)
    .forEach(([, i]) => whole[i]++);
  return whole;
}

/** 100 books on their shelves, one for each 1% of the torrents. */
function bookcase(groups) {
  const percent = percentages(groups.map((group) => group.count));
  const summary = groups.map((group, i) => `${group.label}: ${percent[i]}%`);
  const books = groups
    .flatMap((group, i) => Array(percent[i]).fill({ color: group.color, title: summary[i] }))
    .map(({ color, title }, i) => {
      const height = 70 + ((i * i * 17 + i * 5) % 31); // uneven, like real books: it means nothing
      return `<i style="height:${height}%;--color:${color}" title="${esc(title)}"></i>`;
    });
  const shelves = [0, 25, 50, 75].map((k) => `<div class="shelf">${books.slice(k, k + 25).join("")}</div>`);
  return `<div class="bookcase" role="img" aria-label="${esc(summary.join(", "))}">${shelves.join("")}</div>`;
}

function renderPreservation() {
  const today = PRESERVATION.hoy;
  const { cero, uno, riesgo, pocos, bien } = today.grupos;
  const groups = [
    { count: cero.torrents, color: "var(--c0)", label: t("people.0") },
    { count: uno.torrents, color: "var(--s1)", label: t("people.1") },
    { count: riesgo.torrents, color: "var(--s2)", label: t("people.2") },
    { count: pocos.torrents + bien.torrents, color: "var(--s3)", label: t("people.4") },
  ].filter((group) => group.count);
  if (!groups.length) return;
  const legend = groups.map(
    ({ count, color, label }) =>
      `<span><i style="background:${color}"></i>${esc(label)}: ${num(count)}</span>`,
  );
  const nobodyNow = today.cero_ahora == null ? "" : t("stats.nobody", { a: num(today.cero_ahora) });
  $("#preservation-stats").innerHTML = `
    <div class="headline-figures">${headlineFigures(today)}</div>
    <h3>${esc(t("stats.hundred"))}</h3>
    ${bookcase(groups)}
    <div class="legend">${legend.join("")}</div>
    <p class="note">${esc(t("stats.note", { h: num(today.horas || 24) }))} ${esc(nobodyNow)}</p>`;
  $("#preservation-stats").hidden = false;
}

/* ---------------------------------------------------------------- the five guardians with the most points this month */

function renderGuardians() {
  if (!GUARDIANS.length) return;
  const head = ["guardian", "points", "stored"].map((k) => `<th scope="col">${esc(t("guardians." + k))}</th>`);
  const rows = GUARDIANS.map(
    (g, i) =>
      `<tr><td class="rank">${i + 1}</td><td><b>${esc(g.apodo)}</b></td><td>${num(g.puntos_mes)}</td><td>${formatBytes(1e9 * g.gb)}</td></tr>`,
  );
  $("#top-guardians").innerHTML =
    `<table><thead><tr><th></th>${head.join("")}</tr></thead><tbody>${rows.join("")}</tbody></table>`;
  $("#guardians").hidden = false;
}

/* ---------------------------------------------------------------- donations */

function renderWallets(wallets) {
  if (!wallets.length) return;
  $("#donate").innerHTML = wallets
    .map(
      (a) =>
        `<div class="wallet"><b>${esc(a.nombre)}${a.nota ? `<small>${esc(a.nota)}</small>` : ""}</b><code>${esc(a.valor)}</code>` +
        (/^https:\/\//.test(a.valor)
          ? `<a class="button" href="${esc(a.valor)}" rel="noopener">${esc(t("open"))}</a>`
          : `<button class="button" data-copy="${esc(a.valor)}">${esc(t("copy"))}</button>`) +
        "</div>",
    )
    .join("");
}
// public accounts: what the month costs, what came in and the goals (the catalog sends them when there are any)
function renderAccounts(d) {
  if (!d) return;
  const usd = (x) => "$" + Number(x || 0).toLocaleString(LANG, { maximumFractionDigits: 0 }),
    row = (a, b) => `<div><span>${esc(a)}</span><b>${b}</b></div>`;
  const bar = (a, b) =>
    `<progress max="100" value="${b ? Math.min(100, Math.round((100 * a) / b)) : 0}"></progress>`;
  const costs = d.costos || [],
    cost = costs.reduce((a, x) => a + x.usd_mes, 0),
    received = ((d.recibido || []).slice(-1)[0] || {}).usd || 0;
  $("#accounts").innerHTML =
    `<div class="accounts"><h3>${esc(t("accounts.title"))}${d.actualizado ? " · " + esc(d.actualizado) : ""}</h3>${costs.map((x) => row(x.concepto, usd(x.usd_mes))).join("")}
    ${cost ? row(t("accounts.total"), usd(cost)) + bar(received, cost) + `<small>${esc(t("accounts.covered", { p: Math.min(100, Math.round((100 * received) / cost)) }))}</small>` : ""}
    ${(d.metas || []).map((m) => row(m.nombre, usd(m.juntado) + " / " + usd(m.usd)) + bar(m.juntado, m.usd) + (m.nota ? `<small>${esc(m.nota)}</small>` : "")).join("")}</div>`;
}
// the search travels in the #, so it never reaches the site's logs
$("#search-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $("#q").value.trim();
  if (q) location.href = "search/#" + new URLSearchParams({ q });
});
$("#space-form").addEventListener("submit", (e) => {
  e.preventDefault();
  location.href = "preserve/#gb=" + $("#space").value;
});
/** What just loaded pushed the page down: go again to the #section of the address, unless the reader moved on. */
let moved = false;
["wheel", "touchmove", "keydown"].forEach((k) => addEventListener(k, () => (moved = true), { passive: true }));
function backToSection() {
  if (moved || location.hash.length < 2) return;
  document.getElementById(location.hash.slice(1))?.scrollIntoView({ behavior: "instant" });
}
startLanguage(render);
fetch(API + "/api/info")
  .then((r) => r.json())
  .then((d) => {
    INFO = d;
    render();
  })
  .catch(() => {});
fetch(API + "/api/c/guardians?orden=mes")
  .then((r) => (r.ok ? r.json() : null))
  .then((d) => {
    GUARDIANS = (d?.guardianes || []).filter((g) => g.puntos_mes > 0).slice(0, 5);
    renderGuardians();
    backToSection();
  })
  .catch(() => {});
fetch(API + "/api/preservation")
  .then((r) => (r.ok ? r.json() : null))
  .then((d) => {
    if (d && d.hoy) {
      PRESERVATION = d;
      render();
      backToSection();
    }
  })
  .catch(() => {});
