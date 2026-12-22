/* ================================================================ lo que guardo (piezas para la biblioteca) */
const MAPA_WEB = "https://thelastshelf.org/map/";
function enlaceMapa(x) {
  const mias = x.rangos.slice(0, 1500).map(([a, b]) => a === b ? a : a + "-" + b).join(".");
  return `${MAPA_WEB}#t=${x.btih}&mine=${mias}`;
}
const nombreCorto = n => String(n || "").replace(/\.torrent$/, "").replace(/^annas_archive_(data|meta)__aacid__/, "");
const coleccion = n => { const m = String(n || "").match(/^annas_archive_(?:data|meta)__aacid__(.+?)__\d{8}T/); return m ? m[1] : (String(n).match(/^([a-z_]+?)_?\d/) || [, ""])[1]; };
const pct = (a, b) => { const x = 100 * a / (b || 1); return x > 0 && x < 1 ? "<1 %" : Math.round(x) + " %"; };
async function pintarGuardo() {
  const lista = $("#gu-lista");
  if (!lista.querySelector(".gu-t")) lista.innerHTML = `<p class="gris">${esc(t("gu.cargando"))}</p>`;
  let d;
  if (!$("#gu-act")) $("#gu-cifras").insertAdjacentHTML("afterend", `<p class="gris peq oculto" id="gu-act" data-t="gu.act">${esc(t("gu.act"))}</p>`);
  try { d = await api("/api/my-pieces"); } catch (e) { lista.innerHTML = `<p class="gris">${esc(e.message)}</p>`; return; }
  let manda = false;
  try { const c = await api("/api/config"); manda = !!c.estadisticas_anonimas; APODO_MAPA = manda && !!c.apodo_en_mapa; } catch (_) {}
  if (!YO) { try { YO = await api("/api/community/me"); } catch (_) {} }
  const xs = d.torrents || [];
  // a big library is still being read in the background: show what we have and look again
  clearTimeout(pintarGuardo.otra);
  if (d.updating) pintarGuardo.otra = setTimeout(() => { if (location.hash.slice(1).split("/")[0] === "keeping") pintarGuardo(); }, 15000);
  $("#gu-act").classList.toggle("oculto", !d.updating);
  const suma = k => xs.reduce((a, x) => a + (x[k] || 0), 0);
  $("#gu-cifras").innerHTML = [[humano(suma("bytes")), t("gu.c.bytes")], [miles(xs.length), t("gu.c.torrents")],
    [miles(suma("tiene")), t("gu.c.piezas")], [humano(suma("subido")), t("gu.c.subido")]]
    .map(([v, k]) => `<div class="gu-cifra"><b>${esc(!xs.length && d.updating ? "…" : v)}</b><span>${esc(k)}</span></div>`).join("");
  const conCuenta = YO && !YO.sin_cuenta;
  $("#gu-priv").innerHTML = `<span class="ico">${APODO_MAPA && conCuenta ? "👤" : "🕶️"}</span>
    <div style="flex:1">${esc(APODO_MAPA && conCuenta ? t("gu.priv.con", {a: YO.apodo}) : t("gu.priv.anon"))}<div class="gris peq">${esc(t("gu.priv.nota"))}</div></div>
    ${conCuenta ? `<label><input type="checkbox" id="gu-mapa" ${APODO_MAPA ? "checked" : ""}>${esc(t("gu.priv.ck"))}</label>` : `<a href="#settings" class="peq">${esc(t("gu.priv.cuenta"))}</a>`}`;
  if (!manda) {
    $("#gu-priv").innerHTML = `<span class="ico">🔒</span><div style="flex:1">${esc(t("gu.off.t"))}<div class="gris peq">${esc(t("gu.off.p"))}</div></div><button class="btn" id="gu-encender">${esc(t("gu.off.b"))}</button>`;
    $("#gu-encender").onclick = async () => { try { await api("/api/config", {estadisticas_anonimas: true}); aviso(t("gu.off.o")); pintarGuardo(); } catch (e) { aviso(e.message); } };
  }
  if (!xs.length && d.updating) { lista.innerHTML = `<p class="gris">${esc(t("gu.cargando"))}</p>`; return; }
  if (!xs.length) {
    lista.innerHTML = `<div class="caja gu-vacio"><div class="ico">📦</div><p><b>${esc(t("gu.nada"))}</b></p>
      <p class="gris peq">${esc(t("gu.nada2"))}</p><a class="btn pri" href="#search">${esc(t("gu.buscar"))}</a></div>`;
    return;
  }
  lista.innerHTML = xs.map((x, k) => `<div class="gu-t">
      <div><h3 title="${esc(x.nombre)}">${esc(nombreCorto(x.nombre))}</h3>
        <div class="meta"><span>${esc(coleccion(x.nombre) || "")}</span><span class="gu-chip">${esc(x.via === "motor" ? t("gu.motor") : "qBittorrent")}</span><span class="gu-chip" id="gu-se-${k}">…</span></div></div>
      <a class="btn pri" href="${esc(enlaceMapa(x))}" target="_blank" rel="noopener">🗺️ ${esc(t("gu.ver"))}</a>
      <div class="gu-franja" title="${esc(t("gu.franja"))}">${x.rangos.slice(0, 400).map(([a, b]) => `<i style="left:${(100 * a / x.total).toFixed(3)}%;width:${(100 * (b - a + 1) / x.total).toFixed(3)}%"></i>`).join("")}</div>
      <div class="gu-pie"><span>${esc(t("gu.pie", {n: miles(x.tiene), t: miles(x.total), p: pct(x.tiene, x.total), b: humano(x.bytes)}))}</span><span>${esc(t("gu.subido", {b: humano(x.subido || 0)}))}</span></div>
    </div>`).join("");
  // seeders de hoy de cada torrent (del censo diario): cuánto ayuda lo que guardas
  xs.slice(0, 40).forEach(async (x, k) => {
    try {
      const r = await api("/api/c/map/b/" + x.btih), se = r.seeders ?? null, el = $("#gu-se-" + k);
      if (!el) return;
      if (se == null) { el.remove(); return; }
      el.className = "gu-chip " + (se <= 1 ? "raro" : se <= 3 ? "pocos" : "bien");
      el.textContent = t(se <= 1 ? "gu.se.raro" : se <= 3 ? "gu.se.pocos" : "gu.se.bien", {n: se});
    } catch (_) { const el = $("#gu-se-" + k); if (el) el.remove(); }
  });
}
// la «?» de ayuda dentro de una casilla solo muestra la ayuda: no marca ni desmarca la casilla
document.addEventListener("click", ev => { const i = ev.target.closest(".info"); if (i && i.closest("label")) { ev.preventDefault(); i.focus(); } });
document.addEventListener("change", async ev => {
  if (ev.target.id !== "aj-com-mapa" && ev.target.id !== "gu-mapa") return;
  try { await api("/api/config", ev.target.checked ? {apodo_en_mapa: true, estadisticas_anonimas: true} : {apodo_en_mapa: false}); APODO_MAPA = ev.target.checked; if (APODO_MAPA && $("#c-estadisticas_anonimas")) $("#c-estadisticas_anonimas").checked = true; document.querySelectorAll("#aj-com-mapa,#gu-mapa").forEach(c => c.checked = APODO_MAPA); aviso(t(ev.target.checked ? "gu.apodo_on" : "gu.apodo_off")); if (location.hash === "#keeping") pintarGuardo(); } catch (e) { aviso(e.message); }
});

