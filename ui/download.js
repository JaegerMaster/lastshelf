/* ================================================================ descargar */
async function abrirDescargar() {
  LISTAS = await api("/api/lists"); REGLAS = await api("/api/rules");
  const nr = REGLAS.incluir.length + REGLAS.excluir.length + REGLAS.siempre.length;
  $("#sel-resumen").textContent = t("desc.resumen", {q: Object.keys(LISTAS.quiero).length, n: Object.keys(LISTAS.no_quiero).length, r: nr});
  pintarPlan(await api("/api/plan"));
  sondearTarea(null, null);
  estadoQbit(); estadoMotor(); tSondeo = setInterval(() => { estadoQbit(); estadoMotor(); }, 5000);
}
async function cargarAdoptar(r) {
  const caja = $("#adoptar");
  if (!r || !r.archivos) { caja.innerHTML = ""; return; }
  try {
    const media = Math.round((r.bytes_elegidos || r.bytes) / Math.max(1, r.archivos));
    const a = await api(`/api/adopt?bytes=${media}&n=3&piezas=1`);
    caja.innerHTML = `<div class="adoptar"><h3>🌱 ${esc(t("adop.t"))}</h3><p class="gris peq">${esc(t("adop.ayuda"))}</p>
      ${a.resultados.length ? a.resultados.map(l => `<div class="adop-item"><span class="chip ambar">${esc(t("adop.seeders", {s: l.adoptar.seeders}))}</span>${filaResultado(l)}</div>`).join("")
        : `<p class="gris peq">${esc(t("adop.nada"))}</p>`}
      ${a.resultados.length ? `<button class="btn chico" id="adop-otros">${esc(t("adop.otros"))}</button>` : ""}</div>`;
    const o = $("#adop-otros"); if (o) o.onclick = () => cargarAdoptar(r);
  } catch { caja.innerHTML = ""; }
}
async function estadoMotor() {
  const caja = $("#motor"); if (!caja) return;
  let m; try { m = await api("/api/pieces"); } catch (e) { caja.innerHTML = `<div class="aviso">${esc(e.message)}</div>`; return; }
  if (!m.disponible) { caja.innerHTML = `<div class="aviso">${esc(t("motor.sin_lt"))}</div>`; return; }
  if (!m.torrents.length) { caja.innerHTML = `<p class="gris peq">${esc(t("motor.vacio"))}</p>`; return; }
  caja.innerHTML = `<p class="peq gris" style="overflow-wrap:anywhere">${esc(t("motor.resumen", {c: m.carpeta, b: humano(m.subido_total)}))}</p>
    <table class="rayas fija t-motor"><tr><th>${t("ficha.torrent")}</th><th>${t("q.progreso")}</th><th class="num">↓</th><th class="num">↑</th><th class="num">${t("q.compartido")}</th><th></th></tr>
    ${m.torrents.map(x => { const ex = x.extras, corto = x.ruta.split("/").pop();
      const cuenta = MOTOR_PROPIO && !x.libros ? (x.bloques_donados ? t("motor.bloques", {n: x.bloques_donados}) : t("motor.lista"))
        : t("motor.libros", {l: x.listos - Math.min(ex, x.listos), n: x.libros - ex});
      return `<tr><td title="${esc(corto)}">${x.donado ? "💚 " : ""}${esc(corto)}<div class="peq gris">${x.metadatos ? "" : esc(t("motor.metadatos"))} ${esc(t("motor.pares", {s: x.seeds, p: x.pares}))}</div></td>
      <td>${x.quiero_bytes ? `<div class="barra-prog"><i style="width:${x.libros && x.listos >= x.libros ? 100 : (100 * x.tengo_bytes / x.quiero_bytes).toFixed(1)}%"></i></div><div class="peq gris" title="${esc(t("motor.bajado", {a: humano(x.libros && x.listos >= x.libros ? x.quiero_bytes : x.tengo_bytes), b: humano(x.quiero_bytes)}))}${x.paquete_bytes ? " · " + esc(t("motor.paquete", {p: humano(x.paquete_bytes)})) : ""}">${esc(humano(x.libros && x.listos >= x.libros ? x.quiero_bytes : x.tengo_bytes))} / ${esc(humano(x.quiero_bytes))} · ${esc(cuenta)}</div>` : esc(cuenta)}${ex ? ` <span class="chip">${esc(t("motor.extras", {x: ex}))}</span>` : ""}${x.errores ? ` <span class="chip rojo">⚠ ${x.errores}</span>` : ""}${x.fallo ? `<div class="chip rojo" style="margin:4px 0 0;white-space:normal">⚠ ${esc(trMsg(x.fallo))}</div>` : ""}</td>
      <td class="num">${humano(x.bajada)}/s</td><td class="num">${humano(x.subida)}/s</td><td class="num">${humano(x.subido_total)}</td>
      <td><button class="btn chico" data-quitar-motor="${x.btih}" data-nombre="${esc(corto)}" data-tipo="${x.conserva ? "libros" : x.donado ? "donado" : ""}">${esc(t("motor.quitar"))}</button></td></tr>`; }).join("")}</table>
    ${m.log.length ? `<details><summary class="peq gris">${esc(t("motor.registro"))}</summary><div class="log">${esc(trLog(m.log))}</div></details>` : ""}`;
}
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-quitar-motor]"); if (!b) return;
  if (!confirm(b.dataset.tipo ? t("motor.quitar." + b.dataset.tipo, {n: b.dataset.nombre}) : t("motor.quitar.conf"))) return;
  try { await api("/api/pieces/remove", {btih: b.dataset.quitarMotor}); estadoMotor(); } catch (err) { aviso(err.message); }
});
function pintarPlan(p) {
  if (!p || !p.resumen) { $("#plan").innerHTML = ""; $("#adoptar").innerHTML = ""; return; }
  const r = p.resumen;
  cargarAdoptar(r);
  const viejo = p.desactualizado ? `<div class="aviso" style="background:var(--rojo-claro);color:var(--rojo);font-weight:600">${esc(t("plan.viejo"))}</div>` : "";
  const a = p.auto || {}, estados = {downloading: "auto.on", full: "auto.full", done: "auto.done", stopped: "auto.stopped"};
  const auto = a.total && estados[a.state] && !p.desactualizado ? `<div class="aviso" id="plan-auto">${a.on ? "🔄 " : ""}<b>${esc(t(estados[a.state]))}</b>
    <div>${esc(t("auto.n", {n: miles(a.books || 0), t: miles(a.total)}))}</div><div class="barra-prog" style="margin:8px 0"><i style="width:${Math.min(100, 100 * (a.books || 0) / a.total).toFixed(1)}%"></i></div>
    ${a.state === "done" ? "" : `<button class="btn chico" id="auto-stop" type="button" data-on="${a.on ? "" : "1"}">${esc(t(a.on ? "auto.stop" : "auto.go"))}</button>`}</div>` : "";
  $("#plan").innerHTML = viejo + auto + `<div class="cifras">
    <div class="caja"><div class="gris peq">${t("plan.archivos")}</div><div class="num-grande">${miles(r.archivos)}</div></div>
    <div class="caja" title="${esc(t("plan.piezas_ayuda"))}"><div class="gris peq">${t("plan.bajar")}</div><div class="num-grande">${r.bytes_piezas > r.bytes ? (r.piezas_exactas ? "" : "≤ ") + humano(r.bytes_piezas) : humano(r.bytes)}</div>${r.bytes_piezas > r.bytes ? `<div class="peq gris">${esc(t("plan.libros_pesan", {b: humano(r.bytes)}))}</div>` : ""}</div>
    <div class="caja"><div class="gris peq">${t("plan.torrents")}</div><div class="num-grande">${miles(r.torrents)}</div></div>
    <div class="caja"><div class="gris peq">${t("plan.ahorras")}</div><div class="num-grande">${humano(Math.max(0, r.bytes_torrents_completos - Math.max(r.bytes, r.bytes_piezas || 0)))}</div></div></div>
    ${r.contenedores.archivos ? `<div class="aviso">${esc(t("plan.paquetes", {n: miles(r.contenedores.archivos), b: humano(r.contenedores.bytes), t: r.contenedores.torrents}))}</div>` : ""}
    ${r.paquetes_incluidos && r.paquetes_incluidos.torrents ? `<div class="aviso" style="background:var(--rojo-claro);color:var(--rojo);font-weight:600">${esc(t("plan.paq_incl", {t: r.paquetes_incluidos.torrents, b: humano(r.paquetes_incluidos.bytes), n: miles(r.paquetes_incluidos.archivos_elegidos)}))}</div>` : ""}
    ${r.piezas && r.piezas.archivos ? `<div class="aviso">🧩 ${esc(t("plan.piezas", {n: miles(r.piezas.archivos), b: humano(r.piezas.bytes)}))}</div>` : ""}
    ${r.sin_posicion && r.sin_posicion.archivos ? `<div class="aviso">${esc(t("plan.sin_pos", {n: miles(r.sin_posicion.archivos), b: humano(r.sin_posicion.bytes)}))}</div>` : ""}
    ${r.part ? `<div class="aviso"><b>${esc(t("plan.part", {n: miles(r.archivos), t: miles(r.part.total_books), b: humano(r.part.total_bytes)}))}</b><br>${esc(t("plan.part2"))}
      ${r.part.package_books ? `<br>${esc(t("plan.part_paq", {n: miles(r.part.package_books)}))}` : ""}
      </div>` : ""}
    ${r.sin_torrent.archivos ? `<div class="aviso">${esc(t("plan.sin_t", {n: miles(r.sin_torrent.archivos)}))}</div>` : ""}
    <p class="gris peq">${esc(t("plan.del", {f: p.creado}))}</p>
    <table class="rayas"><tr><th>${t("plan.coleccion")}</th><th class="num">${t("plan.torrents")}</th><th class="num">${t("plan.archivos")}</th><th class="num">${t("tabla.tamano")}</th></tr>
    ${r.grupos.slice(0, 15).map(([g, nt, na, b]) => `<tr><td>${esc(g)}</td><td class="num">${miles(nt)}</td><td class="num">${miles(na)}</td><td class="num">${humano(b)}</td></tr>`).join("")}</table>`;
}
$("#plan").addEventListener("click", async e => {
  if (e.target.id !== "auto-stop") return;
  try { await api("/api/plan/auto", {on: !!e.target.dataset.on}); pintarPlan(await api("/api/plan")); } catch (x) { aviso(x.message); }
});
$("#calcular").onclick = async () => {
  const b = $("#calcular"), texto = b.textContent, t0 = Date.now();
  // que se note que está trabajando: botón ocupado + caja con el avance y los segundos
  b.disabled = true; b.innerHTML = `<span class="girando" aria-hidden="true"></span> ${esc(t("plan.calculando"))}`;
  $("#plan").innerHTML = `<div class="vacio" id="plan-espera"><span class="girando" aria-hidden="true"></span>${esc(t("plan.calculando"))}<div class="peq gris" id="plan-avance">${esc(t("plan.espera"))}</div></div>`;
  const reloj = setInterval(async () => {
    const x = await api("/api/task").catch(() => null), av = $("#plan-avance");
    if (av) av.textContent = `${Math.round((Date.now() - t0) / 1000)} s · ${trMsg(((x && x.log) || []).slice(-1)[0] || t("plan.espera")).trim()}`;
  }, 1000);
  const acabar = () => { clearInterval(reloj); b.disabled = false; b.textContent = texto; };
  try { await api("/api/plan", {contenedores: $("#contenedores").checked}); sondearTarea("Calcular plan", async x => {
    acabar();
    if (x && x.fin === "error") aviso(trMsg((x.log[x.log.length - 1] || "").replace(/^ERROR: /, "")));
    pintarPlan(await api("/api/plan"));
  }); }
  catch (e) { acabar(); aviso(e.message); pintarPlan(await api("/api/plan").catch(() => ({}))); }
};
$("#enviar").onclick = async () => {
  try {
    const p = await api("/api/plan");
    if (!p.resumen) return aviso(t("plan.primero"));
    if (p.desactualizado) return aviso(t("plan.viejo"));
    const part = p.resumen.part, solo = +$("#max-t").value || 0;
    if (part && !solo) {
      if (!confirm(t("plan.confirm_big", {n: miles(part.total_books), b: humano(part.total_bytes)}))) return;
    } else if (!confirm(t("plan.confirmar", {t: miles($("#max-t").value || p.resumen.torrents), b: humano(p.resumen.bytes)}))) return;
    const pq = p.resumen.paquetes_incluidos;
    if (pq && pq.torrents && !confirm(t("plan.confirmar_paq", {b: humano(pq.bytes), t: pq.torrents}))) return;
    const r = await api("/api/download", {max_torrents: +$("#max-t").value || 0}); sondearTarea(r.tarea || "Enviar a qBittorrent", async () => { estadoQbit(); estadoMotor(); if (p.resumen.part) pintarPlan(await api("/api/plan")); });
  } catch (e) { aviso(e.message); }
};
$("#donar").onclick = async () => {
  const gb = +$("#don-gb").value || 0; if (gb <= 0) return;
  if (!confirm(t("don.confirmar", {g: miles(gb)}))) return;
  try { await api("/api/donate", {gb}); sondearTarea("Donar espacio", () => { estadoQbit(); estadoMotor(); }); } catch (e) { aviso(e.message); }
};
$("#parar").onclick = () => api("/api/task/stop", {}).then(() => aviso(t("parando")));
function sondearTarea(nombre, alAcabar) {
  const caja = $("#log");
  const tick = async () => {
    const x = await api("/api/task").catch(() => null);
    if (!x || !x.nombre || (nombre && x.nombre !== nombre)) return;
    caja.classList.remove("oculto"); caja.textContent = `${trMsg(x.nombre)}${x.activa ? " (" + t("en_marcha") + ")" : ""}\n` + trLog(x.log); caja.scrollTop = 1e9;
    if (x.activa) setTimeout(tick, 1500); else if (alAcabar) { alAcabar(x); alAcabar = null; }
  };
  tick();
}
async function estadoQbit() {
  const m = await revisarMetodo();
  const sobra = MOTOR_PROPIO && !(m && m.qbit_usado && m.qbit && m.qbit.ok);  // nada que enseñar de qBittorrent
  $("#qbit").classList.toggle("oculto", sobra);
  if (sobra) return;
  try {
    const q = await api("/api/qbit/status"), tr = q.transfer || {};
    marcarQbit(true, q.version);
    const ts = q.torrents.sort((a, b) => a.progress - b.progress);
    $("#qbit").innerHTML = `<p class="peq gris">${esc(t("q.resumen", {v: q.version, d: humano(tr.dl_info_speed), u: humano(tr.up_info_speed), c: humano(tr.up_info_data)}))}</p>
      ${ts.length ? `<table class="rayas fija t-qbit"><tr><th>${t("ficha.torrent")}</th><th>${t("q.progreso")}</th><th class="num">↓</th><th class="num">↑</th><th class="num">${t("q.compartido")}</th><th>${t("q.estado")}</th><th></th></tr>
      ${ts.slice(0, 300).map(x => `<tr><td title="${esc(x.donado ? t("q.donado") + ": " + x.name : x.name)}">${x.donado ? "💚 " : ""}${esc(x.name)}</td><td><div class="barra-prog"><i style="width:${(x.progress * 100).toFixed(1)}%"></i></div><span class="peq gris">${esc(t("q.de", {p: (x.progress * 100).toFixed(1), t: humano(x.size)}))}${x.real > x.size * 1.05 ? ` · <span title="${esc(t("plan.piezas_ayuda"))}">${esc(t("q.real", {b: humano(x.real)}))}</span>` : ""}</span></td>
        <td class="num">${humano(x.dlspeed)}/s</td><td class="num">${humano(x.upspeed)}/s</td><td class="num">${humano(x.uploaded)}</td><td>${esc(t("e." + x.state) === "e." + x.state ? x.state : t("e." + x.state))}</td>
        <td><button class="btn chico" data-quitar-qbit="${esc(x.hash)}" data-nombre="${esc(x.name)}" title="${esc(t("q.quitar_tip"))}">${esc(t("q.quitar"))}</button></td></tr>`).join("")}</table>`
      : vacioHtml("🧲", esc(t("q.vacio")))}`;
  } catch (e) { marcarQbit(false); $("#qbit").innerHTML = `<div class="aviso">${t("q.error", {e: esc(e.message)})}</div>`; }
}
