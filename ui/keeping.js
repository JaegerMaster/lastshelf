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
  if (!lista.querySelector(".t-marco")) lista.innerHTML = `<p class="gris">${esc(t("gu.cargando"))}</p>`;
  let d;
  if (!$("#gu-act")) $("#gu-cifras").insertAdjacentHTML("afterend", `<p class="gris peq oculto" id="gu-act" data-t="gu.act">${esc(t("gu.act"))}</p>`);
  try { d = await api("/api/my-pieces"); } catch (e) { lista.innerHTML = `<p class="gris">${esc(e.message)}</p>`; return; }
  let manda = false;
  try { const c = await api("/api/config"); manda = !!c.estadisticas_anonimas; APODO_MAPA = manda && !!c.apodo_en_mapa; } catch (_) {}
  if (!YO) { try { YO = await api("/api/community/me"); } catch (_) {} }
  const xs = d.torrents || [];
  // a big library is still being read in the background: show what we have and look again
  clearTimeout(pintarGuardo.otra);
  if (d.updating) pintarGuardo.otra = setTimeout(() => { if (location.hash.slice(1).split("/")[0] === "keeping") pintarGuardo(); }, xs.length > (pintarGuardo.had || 0) || !xs.length ? 3000 : 15000);
  pintarGuardo.had = xs.length;
  $("#gu-act").classList.toggle("oculto", !d.updating);
  const suma = k => xs.reduce((a, x) => a + (x[k] || 0), 0);
  $("#gu-cifras").innerHTML = [[humano(suma("bytes")), t("gu.c.bytes")], [miles(xs.length), t("gu.c.torrents")],
    [miles(suma("tiene")), t("gu.c.piezas")], [humano(suma("subido")), t("gu.c.subido")]]
    .map(([v, k]) => `<div class="gu-cifra"><b>${esc(!xs.length && d.updating ? "…" : v)}</b><span>${esc(k)}</span></div>`).join("");
  const conCuenta = YO && !YO.sin_cuenta;
  const llamada = (icono, titulo, texto, acc) => aviso2("todo", titulo, texto, acc, {icono});
  $("#gu-priv").innerHTML = llamada(APODO_MAPA && conCuenta ? "user" : "eyeoff", APODO_MAPA && conCuenta ? t("gu.priv.con", {a: YO.apodo}) : t("gu.priv.anon"), t("gu.priv.nota"),
    conCuenta ? `<label><input type="checkbox" id="gu-mapa" ${APODO_MAPA ? "checked" : ""}>${esc(t("gu.priv.ck"))}</label>` : `<a href="#settings" class="peq">${esc(t("gu.priv.cuenta"))}</a>`);
  if (!manda) {
    $("#gu-priv").innerHTML = llamada("lock", t("gu.off.t"), t("gu.off.p"), `<button class="btn" id="gu-encender">${esc(t("gu.off.b"))}</button>`);
    $("#gu-encender").onclick = async () => { try { await api("/api/config", {estadisticas_anonimas: true}); aviso(t("gu.off.o")); pintarGuardo(); askOutside(); } catch (e) { aviso(e.message); } };
  }
  pintarCabGuardo(xs, suma("bytes"));
  if (!xs.length && d.updating) { lista.innerHTML = `<p class="gris">${esc(t("gu.cargando"))}</p>`; return; }
  if (!xs.length) {
    lista.innerHTML = vacioHtml("pkg", `<b>${esc(t("gu.nada"))}</b><div class="peq">${esc(t("gu.nada2"))}</div>`, `<a class="btn pri" href="#search">${esc(t("gu.buscar"))}</a>`);
    return;
  }
  GU_XS = xs; pintarTablaGuardo();
  const outside = xs.filter(x => x.outside);  // what you shared in qBittorrent by yourself
  $("#gu-yours").textContent = outside.length ? tn("gu.yours.n", outside.length) + " " + t("gu.yours.p") + " " + t(manda ? "gu.yours.on" : "gu.yours.off") : "";
  // today's seeders of your torrents: how much what you keep helps. The app matches them to the public map by itself;
  // the few that it can't are asked one by one, only if you share the stats
  const mine = await api("/api/my-seeders").catch(() => ({seeders: {}, ask: []}));
  for (const x of xs) if (!mine.ask.includes(x.btih)) SE_GU[x.btih] = mine.seeders[x.btih] ?? SE_GU[x.btih] ?? null;
  pintarTablaGuardo();
  mine.ask.filter(h => !(h in SE_GU)).forEach(async h => {
    let se = null;
    try { se = (await api("/api/c/map/b/" + h)).seeders ?? null; } catch (_) {}
    SE_GU[h] = se; clearTimeout(pintarTablaGuardo.t); pintarTablaGuardo.t = setTimeout(pintarTablaGuardo, 60);
  });
}
const SE_GU = {};  // btih -> seeders de hoy (null = no se sabe)
let GU_XS = [];
function pintarCabGuardo(xs, bytes) {
  const sec = $("#gu-sec");
  ponerCab(sec, {id: "gu-torr", icono: "puzzle", titulo: t("p.gu.torrents"), resumen: xs.length ? esc(tn("p.gu.res", xs.length, {b: humanoE(bytes)})) : ""});
}
// riesgo según los seeders de hoy: rojo = 1, ámbar = pocos, verde = bien
const riesgoGuardo = se => se == null ? "" : estado(se <= 1 ? "mal" : se <= 3 ? "ojo" : "ok", t(se <= 1 ? "gu.se.raro" : se <= 3 ? "gu.se.pocos" : "gu.se.bien", {n: se}));
const franja = x => `<div class="gu-franja" title="${esc(t("gu.franja"))}">${x.rangos.slice(0, 400).map(([a, b]) => `<i style="left:${(100 * a / x.total).toFixed(3)}%;width:${(100 * (b - a + 1) / x.total).toFixed(3)}%"></i>`).join("")}</div>`;
function pintarTablaGuardo() {
  if (!$("#gu-lista") || !GU_XS.length) return;
  tablaOrdenable({id: "gu-lista", nombre: t("gu.c.torrents"), limite: 10, clave: x => x.btih, filas: GU_XS,
    porDefecto: (a, b) => (SE_GU[a.btih] ?? 99) - (SE_GU[b.btih] ?? 99),  // los más raros primero
    cols: [
      {k: "n", titulo: t("gu.th1"), orden: x => norm(nombreCorto(x.nombre)), html: x => `<span class="corta" title="${esc(x.nombre)}">${esc(nombreCorto(x.nombre))}</span><div class="gris peq">${esc(coleccion(x.nombre) || "")} · ${esc(x.via === "motor" ? t("gu.motor") : "qBittorrent")}${x.outside ? ` <span class="chip verde" title="${esc(t("gu.yours.p"))}">${esc(t("gu.yours"))}</span>` : ""}</div>`},
      {k: "p", titulo: t("gu.th3"), clase: "gu-celda", orden: x => x.tiene / (x.total || 1), html: x => `${franja(x)}<div class="gris peq num">${esc(t("gu.pie", {n: miles(x.tiene), t: miles(x.total), p: pct(x.tiene, x.total), b: humanoE(x.bytes)}))}</div>`},
      {k: "b", titulo: t("gu.th4"), num: true, orden: x => x.bytes, html: x => esc(humanoE(x.bytes))},
      {k: "u", titulo: t("p.gu.subido"), num: true, orden: x => x.subido || 0, html: x => esc(humanoE(x.subido || 0))},
      {k: "s", titulo: t("ficha.seeders"), orden: x => SE_GU[x.btih] ?? 99, html: x => x.btih in SE_GU ? riesgoGuardo(SE_GU[x.btih]) : `<span class="gris">…</span>`},
      {k: "m", titulo: "", html: x => x.outside && !x.exact ? "" : `<a class="ib" href="${esc(enlaceMapa(x))}" target="_blank" rel="noopener" title="${esc(t("gu.ver"))}" aria-label="${esc(t("gu.ver"))}">${ico("map")}</a>`},
    ]});
}
// la «?» de ayuda dentro de una casilla solo muestra la ayuda: no marca ni desmarca la casilla
// a help text near the right edge moves left just enough to be read whole (322 = its widest, with padding)
for (const e of ["pointerover", "focusin"]) document.addEventListener(e, ev => {
  const i = ev.target.closest && ev.target.closest(".info");
  if (i) i.style.setProperty("--over", Math.max(0, i.getBoundingClientRect().left - 10 + 322 + 8 - document.documentElement.clientWidth) + "px");
});
document.addEventListener("click", ev => { const i = ev.target.closest(".info"); if (i && i.closest("label")) { ev.preventDefault(); i.focus(); } });
document.addEventListener("change", async ev => {
  if (ev.target.id !== "aj-com-mapa" && ev.target.id !== "gu-mapa") return;
  try { await api("/api/config", ev.target.checked ? {apodo_en_mapa: true, estadisticas_anonimas: true} : {apodo_en_mapa: false}); APODO_MAPA = ev.target.checked; if (APODO_MAPA && $("#c-estadisticas_anonimas")) $("#c-estadisticas_anonimas").checked = true; document.querySelectorAll("#aj-com-mapa,#gu-mapa").forEach(c => c.checked = APODO_MAPA); aviso(t(ev.target.checked ? "gu.apodo_on" : "gu.apodo_off")); if (location.hash === "#keeping") pintarGuardo(); } catch (e) { aviso(e.message); }
});

