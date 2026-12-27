// The Last Shelf · torrent map: the numbers below the map · SPDX-License-Identifier: AGPL-3.0-or-later
function renderDays() {
  if (!PRESERVATION || !PRESERVATION.hoy) {
    $("#line-chart").innerHTML = `<p class="sub">${esc(t("days.none"))}</p>`;
    return;
  }
  // only the days counted with as many checks as today: the earlier ones can't be compared
  const H = (PRESERVATION.historia || []).filter((h) => h.muestras === PRESERVATION.hoy.muestras),
    W = $("#line-chart").clientWidth,
    A = 280,
    left = 58,
    right = 26,
    bottom = A - 30;
  const total = (h, ks) => ks.reduce((s, k) => s + h.grupos[k].torrents, 0);
  const series = [
    ["days.few", ["cero", "uno", "riesgo"], "var(--s2)"],
    ["days.safe", ["pocos", "bien"], "var(--s3)"],
  ].map(([k, ks, c]) => [k, H.map((h) => total(h, ks)), c]);
  const step = 5000,
    max = step * Math.ceil(Math.max(1, ...series.flatMap((s) => s[1])) / step);
  const X = (i) => (H.length > 1 ? left + 20 + (i * (W - left - right - 20)) / (H.length - 1) : W / 2),
    Y = (v) => bottom - (v / max) * (bottom - 28);
  const dayLabel = (f) => new Date(f + "T12:00").toLocaleDateString(LANG, { day: "numeric", month: "short" }),
    gapX = H.length > 1 ? X(1) - X(0) : W;
  const axes = Array.from({ length: max / step + 1 }, (_, i) => i * step)
    .map(
      (v) =>
        `<line x1="${left}" x2="${W}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line)"/><text x="0" y="${Y(v) + 4}">${n(v)}</text>`,
    )
    .join("");
  const lines = series
    .map(
      ([, v, c]) =>
        `<polyline points="${v.map((x, i) => X(i).toFixed(1) + "," + Y(x).toFixed(1)).join(" ")}" fill="none" stroke="${c}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>` +
        v
          .map(
            (x, i) =>
              `<circle cx="${X(i)}" cy="${Y(x)}" r="5" fill="${c}" stroke="var(--bg)" stroke-width="2"/>`,
          )
          .join(""),
    )
    .join("");
  const ends = [...new Set([0, H.length - 1])].filter((i) => H[i]),
    values = ends
      .flatMap((i) =>
        series.map(
          ([, v], s) =>
            `<text class="value" text-anchor="middle" x="${X(i)}" y="${Y(v[i]) + (v[i] >= series[1 - s][1][i] ? -13 : 24)}">${n(v[i])}</text>`,
        ),
      )
      .join("");
  const dates = ends
    .map((i) => `<text x="${X(i)}" y="${A - 4}" text-anchor="middle">${esc(dayLabel(H[i].fecha))}</text>`)
    .join("");
  const hoverZones = H.map(
    (h, i) =>
      `<rect data-day="${esc(`${dayLabel(h.fecha)} · ${series.map(([k, v]) => `${t(k)}: ${n(v[i])}`).join(" · ")}`)}" x="${X(i) - gapX / 2}" y="0" width="${gapX}" height="${bottom}"/>`,
  );
  $("#line-chart").innerHTML =
    `<svg width="${W}" height="${A}" role="img" aria-label="${esc(H.map((h) => `${dayLabel(h.fecha)}: ${n(total(h, ["cero", "uno", "riesgo"]))} / ${n(total(h, ["pocos", "bien"]))}`).join("; "))}">${axes}${lines}${values}${dates}${hoverZones.join("")}</svg>
    <div class="legend">${series.map(([k, , c]) => `<span><i style="background:${c}"></i>${esc(t(k))}</span>`).join("")}</div>`;
  const a = PRESERVATION.hoy.ayuda || {};
  $("#kept-figures").innerHTML = [
    [n(a.personas), "kept.people"],
    [formatBytes(a.bytes), "kept.bytes"],
    [n(a.libros), "kept.books"],
    [n(a.torrents_raros), "kept.rare"],
  ]
    .map(([v, k]) => `<div class="figure"><b>${v}</b><span>${esc(t(k))}</span></div>`)
    .join("");
}
$("#line-chart").addEventListener("pointermove", (e) => {
  const gl = $("#tooltip"),
    d = e.target.dataset.day;
  gl.style.display = d ? "block" : "none";
  if (!d) return;
  gl.textContent = d;
  gl.style.left = Math.min(e.clientX + 14, innerWidth - gl.offsetWidth - 8) + "px";
  gl.style.top = e.clientY + 14 + "px";
});
$("#line-chart").addEventListener("pointerleave", () => ($("#tooltip").style.display = "none"));
function renderUrgent() {
  const xs = MAP.grupos
    .map(([g, ini, cnt]) => [g, MAP.celdas.slice(ini, ini + cnt).filter((c) => c[0] === 1).length, cnt])
    .filter((x) => x[1])
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6);
  const collectionName = (g) => {
    const s = g
      .split("/")
      .pop()
      .replace(/^upload_files_/, "")
      .replace(/_files$/, "")
      .replace(/_/g, " ")
      .replace("libgen li", "libgen.li")
      .replace("libgen rs", "libgen.rs")
      .replace("academia edu", "academia.edu")
      .replace("non fic", "non-fiction");
    return s[0].toUpperCase() + s.slice(1);
  };
  $("#urgent-list").innerHTML = xs
    .map(
      ([g, u, cnt]) =>
        `<li title="${esc(g)}"><b>${esc(collectionName(g))}</b><i style="--share:${(100 * u) / xs[0][1]}%"></i><span>${esc(t("urgent.of", { a: n(u), b: n(cnt) }))}</span></li>`,
    )
    .join("");
}
function renderCollections() {
  if (!COLLECTIONS) return;
  $("#collections").innerHTML = (SHOW_ALL ? COLLECTIONS.collections : COLLECTIONS.collections.slice(0, 10))
    .map((c) => {
      const p = c.torrents ? Math.round((100 * c.weak) / c.torrents) : 0;
      return `<tr><td style="text-align:left">${esc(c.name)}</td><td class="optional source" style="text-align:left">${esc(c.source)}</td><td class="optional">${n(c.torrents)}</td><td>${formatBytes(c.bytes)}</td><td><div class="risk"><i class="optional" style="--share:${p}%"></i>${p}%</div></td></tr>`;
    })
    .join("");
  $("#more-collections").hidden = COLLECTIONS.collections.length <= 10;
  $("#more-collections").textContent = t(SHOW_ALL ? "collections.fewer" : "collections.more");
}
