/* ================================================================ comunidad (comentarios y reportes de cada libro) */
const TIPOS_REP = ["broken", "wrong_book", "bad_metadata", "duplicate", "bad_quality", "malware"];
let YO = null;
const fechaCorta = s => new Date(s * 1000).toLocaleDateString(LANG, {year: "numeric", month: "short", day: "numeric"});
async function pintarComunidad(md5) {
  const caja = $("#comu"); if (!caja) return;
  caja.dataset.md5 = md5;
  let d;
  try { [YO, d] = await Promise.all([api("/api/community/me").catch(() => ({sin_cuenta: true})), api("/api/c/book/" + md5)]); }
  catch (e) { caja.innerHTML = `<h3>${esc(t("com.titulo"))}</h3><p class="gris">${esc(t("com.no_disp"))}</p>`; return; }
  if (caja.dataset.md5 !== md5) return;
  const cuenta = YO && !YO.sin_cuenta;
  const rep = d.reportes || {}, mis = new Set(d.mis_reportes || []);
  const insig = [d.verificados ? `<span class="chip verde">✔ ${esc(t("com.verificado", {n: d.verificados}))}</span>` : "",
    ...Object.entries(rep).map(([k, n]) => `<span class="chip ${k === "malware" ? "rojo" : "ambar"}">⚠ ${esc(t("com.rep." + k))} · ${n}</span>`)].join("");
  const coms = (d.comentarios_lista || []).map(c => `<div class="coment" data-id="${c.id}">
      <div class="quien"><b>${esc(c.apodo)}</b>${c.rol !== "user" ? ` <span class="chip verde">${esc(t("com.mod"))}</span>` : ""} · ${fechaCorta(c.creado)}${c.editado ? " · " + esc(t("com.editado")) : ""}${c.pendiente ? ` · <span class="chip ambar">${esc(t("com.pendiente"))}</span>` : ""}</div>
      <div class="texto">${esc(c.texto)}</div>
      <div class="acciones">
        <a data-votar="1" class="${c.mi_voto > 0 ? "on" : ""}" title="${esc(t("com.util"))}">▲</a><span>${c.votos}</span><a data-votar="-1" class="${c.mi_voto < 0 ? "on" : ""}">▼</a>
        ${c.mio ? `<a data-com-editar>${esc(t("com.editar"))}</a><a data-com-borrar>${esc(t("com.borrar"))}</a>` : (cuenta ? `<a data-com-marcar>${esc(t("com.marcar"))}</a>` : "")}
      </div></div>`).join("");
  const unirse = `<div class="unirse"><b>${esc(t("com.unirse.t"))}</b><p class="gris" style="margin:4px 0 0">${esc(t("com.unirse.p"))}</p>
      <div class="fila"><input id="com-apodo" maxlength="24" placeholder="${esc(t("com.apodo"))}"><button class="btn pri" id="com-crear">${esc(t("com.crear"))}</button></div>
      <div class="fila"><input id="com-token" placeholder="tls_…" style="flex:1;min-width:200px"><button class="btn" id="com-usar">${esc(t("com.usar"))}</button></div></div>`;
  caja.innerHTML = `<h3>${esc(t("com.titulo"))}</h3>
    ${insig ? `<div class="insignias">${insig}</div>` : ""}
    <div class="gris" style="font-size:14px">${esc(t("com.algo_mal"))}</div>
    <div class="reportar">${TIPOS_REP.map(k => `<button class="btn${mis.has(k) ? " hecho" : ""}" data-reportar="${k}" ${cuenta ? "" : "disabled"}>${mis.has(k) ? "✓ " : ""}${esc(t("com.rep." + k))}</button>`).join("")}</div>
    <div>${coms || `<p class="gris">${esc(t("com.vacio"))}</p>`}</div>
    ${cuenta ? `<div style="margin-top:12px"><textarea id="com-texto" maxlength="4000" placeholder="${esc(t("com.escribe"))}"></textarea>
        <div class="fila"><button class="btn pri" id="com-publicar">${esc(t("com.publicar"))}</button>
        <span class="gris" style="font-size:13px">${esc(t("com.como", {apodo: YO.apodo}))} · <a href="javascript:void 0" id="com-ver-token">${esc(t("com.ver_token"))}</a> · <a href="https://thelastshelf.org/guardians/" target="_blank" rel="noopener">${esc(t("com.guardianes"))}</a> · <a href="https://thelastshelf.org/community/" target="_blank" rel="noopener">${esc(t("com.foro"))}</a> · <a href="javascript:void 0" id="com-salir">${esc(t("com.salir"))}</a></span></div>
        <label class="gris" style="display:flex;gap:8px;align-items:center;font-size:13.5px;margin-top:8px"><input type="checkbox" id="com-ranking" ${YO.ranking ? "checked" : ""}>${esc(t("com.ranking"))}</label>
        <div id="com-token-caja" class="unirse oculto"><p class="gris" style="margin:0 0 6px">${esc(t("com.token_p"))}</p><code class="mono peq" style="word-break:break-all">${esc(YO.token)}</code>
        <div class="fila"><button class="btn" id="com-copiar">${esc(t("com.copiar"))}</button></div></div></div>` : unirse}`;
}
/* Quitar un torrent de qBittorrent sin borrar sus archivos */
document.addEventListener("click", async ev => {
  const b = ev.target.closest("[data-quitar-qbit]"); if (!b) return;
  if (!confirm(t("q.quitar_conf", {n: b.dataset.nombre}))) return;
  b.disabled = true;
  try { await api("/api/qbit/remove", {hash: b.dataset.quitarQbit}); aviso(t("q.quitado")); b.closest("tr").remove(); }
  catch (e) { b.disabled = false; aviso(e.message); }
});

/* Compartir el torrent completo donde está un libro: cuánto pesa y cuánto ayuda */
function ayudaDe(s) {
  s = s === "" || s == null ? null : +s;
  return s == null ? "?" : s <= 1 ? "critico" : s <= 3 ? "riesgo" : s <= 10 ? "pocos" : "bien";
}
function etiquetaAyuda(s) {
  const a = ayudaDe(s);
  return a === "?" ? "" : `<span class="chip ${a === "critico" ? "rojo" : a === "riesgo" ? "ambar" : a === "pocos" ? "" : "verde"}">${esc(t("sem.et." + a))}</span>`;
}
/* Ventana propia en vez de la del navegador (que se puede bloquear sin que te enteres) */
function ventana(html) {
  const v = document.createElement("div"); v.className = "modal"; v.setAttribute("role", "dialog"); v.setAttribute("aria-modal", "true");
  v.innerHTML = `<div class="modal-caja">${html}</div>`;
  const tecla = e => { if (e.key === "Escape") v.cerrar(); }, antes = document.activeElement;
  v.cerrar = () => { v.remove(); document.removeEventListener("keydown", tecla); window.removeEventListener("hashchange", v.cerrar); if (antes && antes.isConnected) antes.focus(); };
  v.addEventListener("click", e => { if (e.target === v || e.target.closest("[data-cerrar]")) v.cerrar(); });
  document.addEventListener("keydown", tecla); window.addEventListener("hashchange", v.cerrar);
  document.body.appendChild(v); const f = v.querySelector(".btn.pri") || v.querySelector(".btn"); if (f) f.focus();
  return v;
}
document.addEventListener("click", ev => {
  const b = ev.target.closest("[data-sembrar]"); if (!b) return;
  const tam = +b.dataset.tam || 0, a = ayudaDe(b.dataset.seeders);
  const v = ventana(`<h2 style="margin-top:0">${esc(t("sem.tit"))}</h2><p class="mono peq gris" style="overflow-wrap:anywhere">${esc(b.dataset.ruta.split("/").pop())}</p>
    <div class="sem-cifras"><div><b>${tam ? humano(tam) : "?"}</b><span>${esc(t("sem.baja"))}</span></div><div><b>${esc(b.dataset.seeders || "?")}</b><span>${esc(t("sem.hoy"))}</span></div></div>
    <p>${a === "?" ? "" : esc(t("sem.ayuda." + a))}</p><div class="aviso oculto" data-error></div>
    <div class="modal-pie"><button class="btn" type="button" data-cerrar>${esc(t("sem.no"))}</button><button class="btn pri" type="button" data-si>${esc(t("sem.si", {b: tam ? humano(tam) : ""}))}</button></div>`);
  v.querySelector("[data-si]").onclick = async e => {
    const si = e.currentTarget; si.disabled = true; si.innerHTML = `<span class="girando" aria-hidden="true"></span>`;
    try {
      const r = await api("/api/seed", {magnet: b.dataset.magnet, btih: b.dataset.sembrar});
      v.querySelector(".modal-caja").innerHTML = `<h2 style="margin-top:0">💚 ${esc(t(r.ya ? "sem.ok_ya" : "sem.ok"))}</h2>
        <div class="modal-pie"><button class="btn" type="button" data-cerrar>${esc(t("sem.cerrar"))}</button><a class="btn pri" href="#download">${esc(t("sem.ver"))}</a></div>`;
      sembradoEn(b.closest("[data-torr]"), 0);
    } catch (err) { si.disabled = false; si.textContent = t("sem.si", {b: tam ? humano(tam) : ""}); const x = v.querySelector("[data-error]"); x.textContent = err.message; x.classList.remove("oculto"); }
  };
});
/* En la ficha: si ya compartes ese torrent completo, se ve cuánto lleva en vez del botón */
function sembradoEn(caja, p) {
  if (!caja) return;
  caja.querySelector(".torr-b").innerHTML = `<a class="torr-va" href="#download">💚 ${esc(p >= 1 ? t("sem.ya") : t("sem.va", {p: (p * 100).toFixed(1)}))}${p >= 1 ? "" : `<span class="barra-prog"><i style="width:${(p * 100).toFixed(1)}%"></i></span>`}</a>`;
}
async function marcarSembrados() {
  const cajas = [...document.querySelectorAll("#ficha [data-torr]")].filter(c => c.dataset.torr); if (!cajas.length || !INFO.local) return;
  const va = {};
  const [q, m] = await Promise.all([api("/api/qbit/status").catch(() => null), api("/api/pieces").catch(() => null)]);
  for (const x of (q && q.torrents) || []) if (x.donado || (x.total_size && x.size >= x.total_size)) va[x.hash.toLowerCase()] = x.progress;
  for (const x of (m && m.torrents) || []) if (x.donado) va[x.btih.toLowerCase()] = x.quiero_bytes ? x.tengo_bytes / x.quiero_bytes : 0;
  cajas.forEach(c => { if (c.dataset.torr in va) sembradoEn(c, va[c.dataset.torr]); });
}

/* La cuenta de la comunidad también en Ajustes: crear apodo, usar un token, verlo, ranking y salir */
