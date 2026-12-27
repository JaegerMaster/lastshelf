// The Last Shelf · torrent map · SPDX-License-Identifier: AGPL-3.0-or-later
let PRESERVATION = null,
  MAP = null,
  KEPT_ONLY = false,
  SQUARES = [],
  SELECTED = -1,
  MY_INDEX = -1,
  COLLECTIONS = null,
  SHOW_ALL = false;
const n = num;
const COLORS = ["#78716c", "#ef4444", "#f97316", "#eab308", "#10b981"];
const color = (s) =>
  s <= 0 ? COLORS[0] : s === 1 ? COLORS[1] : s <= 3 ? COLORS[2] : s <= 10 ? COLORS[3] : COLORS[4];

function renderFigures() {
  const c = MAP.celdas,
    none = c.filter((x) => x[0] <= 0),
    kept = c.filter((x) => x[2] > 0);
  const h = PRESERVATION && PRESERVATION.hoy;
  $("#figures").innerHTML = [
    [n(c.length), t("figure.torrents")],
    [n(h ? h.grupos.uno.torrents : c.filter((x) => x[0] === 1).length), t("figure.one")],
    [
      n(h && h.cero_ahora != null ? h.cero_ahora : none.length),
      t(h && h.cero_ahora != null ? "figure.none_now" : "figure.none"),
    ],
    [n(kept.length), t("figure.kept")],
  ]
    .map(([a, b]) => `<div class="figure"><b>${a}</b><span>${esc(b)}</span></div>`)
    .join("");
  $("#checked-at").textContent = "· " + t("checked", { f: MAP.fecha });
}
function drawMap() {
  if (!MAP) return;
  const cv = $("#map"),
    width = cv.parentElement.clientWidth,
    px = 8,
    gap = 2,
    perRow = Math.max(20, Math.floor(width / (px + gap)));
  const dpr = window.devicePixelRatio || 1;
  // layout: a title for each collection and then its squares
  let y = 0;
  const pos = [],
    titles = [];
  for (const [g, ini, cnt] of MAP.grupos) {
    const idx = [];
    for (let i = ini; i < ini + cnt; i++) if (!KEPT_ONLY || MAP.celdas[i][2] > 0) idx.push(i);
    if (!idx.length) continue;
    titles.push([g, y + 13, cnt]);
    y += 20;
    idx.forEach((i, k) => pos.push([i, (k % perRow) * (px + gap), y + Math.floor(k / perRow) * (px + gap)]));
    y += Math.ceil(idx.length / perRow) * (px + gap) + 10;
  }
  cv.style.height = y + "px";
  cv.width = width * dpr;
  cv.height = y * dpr;
  const style = getComputedStyle(document.documentElement),
    ink = style.getPropertyValue("--ink");
  const g = cv.getContext("2d");
  g.scale(dpr, dpr);
  g.clearRect(0, 0, width, y);
  g.font = "600 12px system-ui, sans-serif";
  g.fillStyle = style.getPropertyValue("--muted");
  for (const [nom, yy, cnt] of titles) g.fillText(`${nom} · ${n(cnt)}`, 0, yy);
  SQUARES = pos;
  for (const [i, x, yy] of pos) {
    const c = MAP.celdas[i];
    g.fillStyle = color(c[0]);
    g.fillRect(x, yy, px, px);
    if (c[2] > 0) {
      g.strokeStyle = ink;
      g.lineWidth = 1.5;
      g.strokeRect(x + 0.75, yy + 0.75, px - 1.5, px - 1.5);
    }
    if (i === SELECTED) {
      g.strokeStyle = ink;
      g.lineWidth = 2;
      g.strokeRect(x - 2, yy - 2, px + 4, px + 4);
    }
  }
  // your torrent (a link from the app): a thick amber ring and a label above, to find it
  const mine = pos.find((p) => p[0] === MY_INDEX);
  if (mine) {
    const [, x, yy] = mine;
    g.strokeStyle = "#f59e0b";
    g.lineWidth = 3;
    g.strokeRect(x - 4, yy - 4, px + 8, px + 8);
    const txt = "★ " + t("your_torrent"),
      w = g.measureText(txt).width + 12,
      lx = Math.min(Math.max(0, x + px / 2 - w / 2), width - w),
      ly = Math.max(0, yy - 26);
    g.fillStyle = "#f59e0b";
    g.beginPath();
    g.roundRect(lx, ly, w, 18, 9);
    g.fill();
    g.fillStyle = "#1c1300";
    g.font = "700 11.5px system-ui, sans-serif";
    g.fillText(txt, lx + 6, ly + 13);
  }
  $("#loading").style.display = "none";
}
function squareAt(ev) {
  const r = $("#map").getBoundingClientRect(),
    x = ev.clientX - r.left,
    y = ev.clientY - r.top;
  for (const [i, cx, cy] of SQUARES) if (x >= cx - 1 && x <= cx + 9 && y >= cy - 1 && y <= cy + 9) return i;
  return -1;
}
$("#map").addEventListener("mousemove", (ev) => {
  const i = squareAt(ev),
    gl = $("#tooltip");
  if (i < 0) {
    gl.style.display = "none";
    return;
  }
  const c = MAP.celdas[i];
  gl.dataset.i = i;
  gl.innerHTML = `${c[4] ? `<b style="display:block;overflow-wrap:anywhere">${esc(c[4])}</b>` : ""}${esc(t("seeders", { n: c[0] }))} · ${formatBytes(1e9 * c[1])}${c[2] ? ` · ${esc(t("covered", { p: c[2], n: c[3] }))}` : ""}`;
  gl.style.display = "block";
  gl.style.left = ev.clientX + 14 + "px";
  gl.style.top = ev.clientY + 14 + "px";
  if (!c[4]) requestName(i, ev);
});
// the name of the torrent under the cursor (if the map does not bring it, it is asked once and kept)
const NAMES = {};
let nameTimer = null;
function shortName(r) {
  return String(r || "")
    .split("/")
    .pop()
    .replace(/\.torrent$/, "")
    .replace(/annas_archive_(data|meta)__aacid__/, "");
}
function requestName(i, ev) {
  if (NAMES[i]) return showName(i);
  clearTimeout(nameTimer);
  nameTimer = setTimeout(async () => {
    try {
      NAMES[i] = shortName((await (await fetch(API + "/api/c/map/" + i)).json()).ruta);
      showName(i);
    } catch (_) {}
  }, 120);
}
function showName(i) {
  const gl = $("#tooltip");
  if (gl.style.display === "none" || gl.dataset.i != i) return;
  if (!gl.querySelector("b.name"))
    gl.insertAdjacentHTML(
      "afterbegin",
      `<b class="name" style="display:block;overflow-wrap:anywhere">${esc(NAMES[i])}</b>`,
    );
}
$("#map").addEventListener("mouseleave", () => ($("#tooltip").style.display = "none"));
$("#map").addEventListener("click", (ev) => {
  const i = squareAt(ev);
  if (i >= 0) openPanel(i);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closePanel();
});
$("#kept-only").addEventListener("change", (e) => {
  KEPT_ONLY = e.target.checked;
  drawMap();
});
window.addEventListener("resize", () => {
  drawMap();
  if (PRESERVATION) renderDays();
});
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => drawMap());

$("#more-collections").addEventListener("click", () => {
  SHOW_ALL = !SHOW_ALL;
  renderCollections();
});
startLanguage(() => {
  if (MAP) {
    renderFigures();
    drawMap();
    renderUrgent();
  }
  if (PRESERVATION) renderDays();
  renderCollections();
});
fetch(API + "/api/preservation")
  .then((r) => (r.ok ? r.json() : null))
  .then((d) => {
    PRESERVATION = d;
    renderDays();
    if (MAP) renderFigures();
  })
  .catch(() => renderDays());
fetch("../collections.json")
  .then((r) => r.json())
  .then((d) => {
    COLLECTIONS = d;
    renderCollections();
    if (location.hash === "#shelf") $("#shelf").scrollIntoView({ behavior: "instant" });
  })
  .catch(() => {});
fetch(API + "/api/c/map")
  .then((r) => r.json())
  .then(async (d) => {
    MAP = d;
    renderFigures();
    drawMap();
    renderUrgent();
    if (["#shelf", "#time", "#urgent"].includes(location.hash))
      $(location.hash).scrollIntoView({ behavior: "instant" }); // the map just pushed it down
    if (/^[0-9a-f]{40}$/.test(MY_PIECES.btih)) {
      try {
        const x = await (await fetch(API + "/api/c/map/b/" + MY_PIECES.btih)).json();
        if (x.indice >= 0) {
          if (MY_PIECES.ranges.length) MY_INDEX = x.indice;
          await openPanel(x.indice, x);
          const square = SQUARES.find((c) => c[0] === x.indice),
            r = $("#map").getBoundingClientRect();
          if (square)
            window.scrollTo({
              top: window.scrollY + r.top + square[2] - window.innerHeight / 2,
              behavior: "smooth",
            });
        }
      } catch (_) {}
    }
  })
  .catch(() => {
    $("#loading").textContent = t("offline");
  });
