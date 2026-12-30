/* ================================================================ estado de qBittorrent (pastilla) y guía rápida */
let QBIT = null; // null = sin comprobar; {ok, v}
function marcarQbit(ok, v) { QBIT = {ok, v}; pintarQbit(); }
let METODO = null;  // {elegido, activo, qbit, qbit_usado, carpeta} según el programa
async function revisarMetodo() {
  const turn = revisarMetodo.asked = (revisarMetodo.asked || 0) + 1, m = await api("/api/method").catch(() => null);
  if (!m || turn < (revisarMetodo.shown || 0)) return METODO;  // a slow answer does not undo a newer one
  revisarMetodo.shown = turn;
  METODO = m;
  const propio = m.activo === "engine";
  localStorage.setItem("metodo", m.activo);
  if (propio !== MOTOR_PROPIO) { MOTOR_PROPIO = propio; traducirPagina(); if (!SEARCHES) pintarInicio(); }
  pintarQbit();
  return m;
}
// you chose another way to download in another tab
addEventListener("storage", e => { if (e.key === "metodo") revisarMetodo().then(() => { if (enDescargas()) refrescarD(true); }); });
async function revisarQbit() { await revisarMetodo(); if (MOTOR_PROPIO) return; try { marcarQbit(true, (await api("/api/qbit/status")).version); } catch { marcarQbit(false); } }
function pintarQbit() {
  const m = METODO;
  $("#met-ahora").textContent = !m ? "" : m.activo === "engine" ? (m.motor ? t("met.ahora.engine", {c: m.carpeta}) : t("motor.sin_lt"))
    : m.qbit && !m.qbit.ok ? t(m.elegido === "auto" ? "met.cerrado" : "qb.mal") : t("met.ahora.qbit");
  if (MOTOR_PROPIO) {
    const listo = !m || m.motor, q = $("#estado-qbit");
    q.classList.toggle("ok", listo); q.classList.toggle("mal", !listo);
    q.querySelector(".txt").textContent = t("qb.motor"); q.title = t(listo ? "qb.motor.tt" : "motor.sin_lt");
    q.setAttribute("aria-label", q.title); q.href = "#download";
    document.querySelectorAll(".pasos li.qb").forEach(li => li.classList.toggle("hecho", listo));
    $("#bv-qbit").innerHTML = m ? `<code style="overflow-wrap:anywhere">${esc(m.carpeta)}</code>` : "";
    return catalogoEnPastilla();
  }
  const ok = !!(QBIT && QBIT.ok), mal = !!(QBIT && !QBIT.ok), p = $("#estado-qbit");
  p.classList.toggle("ok", ok); p.classList.toggle("mal", mal);
  p.querySelector(".txt").textContent = ok || mal ? "qBittorrent" : t("qb.revisando"); // el color dice el estado; el detalle va en el title
  p.title = ok ? t("qb.ok") + ". " + t("qb.ok.tt", {v: QBIT.v || ""}) : mal ? t("qb.mal") + ". " + t("qb.mal.tt") : "";
  p.setAttribute("aria-label", p.title || t("qb.revisando"));
  p.href = ok ? "#download" : "#settings";
  document.querySelectorAll(".pasos li.qb").forEach(li => li.classList.toggle("hecho", ok));
  $("#bv-qbit").innerHTML = ok ? `<span class="chip verde">${ico("check")} ${esc(t("qb.ok"))}</span>` : mal ? `<span class="chip rojo">${esc(t("qb.mal"))}</span>` : "";
  catalogoEnPastilla();
}
/* En tu equipo la cabecera lleva un solo estado: la pastilla del motor o de qBittorrent también dice si hay
   conexión con el catálogo (en el title; si no la hay, en rojo y con ese texto). Sin pastilla, queda #estado. */
function catalogoEnPastilla() {
  const p = $("#estado-qbit");
  $("#estado").classList.toggle("oculto", !!INFO.local);
  if (!INFO.local) return;
  const sin = INFO.servidor_ok === false;
  const cat = sin ? t("estado.sin") : INFO.registros ? t("estado.archivos", {n: miles(INFO.registros)}) : t("estado.conectando");
  if (sin) { p.classList.remove("ok"); p.classList.add("mal"); p.querySelector(".txt").textContent = t("estado.sin.corto"); p.href = "#settings"; }
  p.title = [cat, p.title].filter(Boolean).join(" · "); p.setAttribute("aria-label", p.title);
  p.dataset.corto = t(p.classList.contains("mal") ? "estado.c.mal" : p.classList.contains("ok") ? "estado.c.ok" : "estado.c.rev");
}
function pedirApoyo(listos) {
  let visto = false; try { visto = localStorage.getItem("apoyo_pedido") === "1"; } catch (_) {}
  const caja = $("#apoyo-mis");
  if (visto || listos < 20 || !(INFO.apoyo || []).length) { if (caja) caja.remove(); return; }
  if (caja) return;
  $(".mis-bar").insertAdjacentHTML("afterend", `<div id="apoyo-mis" class="caja" style="margin:0 0 14px;padding:10px 14px;display:flex;gap:12px;align-items:center;flex-wrap:wrap">
    <span>${ico("heart")} ${esc(t("apoyo.pedir", {n: miles(listos)}))}</span><span style="flex:1"></span>
    <button class="btn chico pri" id="apoyo-mis-si">${esc(t("apoyo.enlace"))}</button><button class="btn chico" id="apoyo-mis-no">${esc(t("apoyo.luego"))}</button></div>`);
  const cerrar = () => { try { localStorage.setItem("apoyo_pedido", "1"); } catch (_) {} $("#apoyo-mis")?.remove(); };
  $("#apoyo-mis-si").onclick = () => { cerrar(); pintarApoyo(); $("#apoyo").classList.remove("oculto"); };
  $("#apoyo-mis-no").onclick = cerrar;
}
const WALLET_NOTES = {"Most private": "apoyo.private", "BEP-20 network only": "apoyo.bep20"};  // the server sends them in English
function pintarApoyo() {
  const l = (INFO.apoyo || []).filter(x => x.nombre && x.valor);
  $("#pie-apoyo").classList.toggle("oculto", !l.length);
  $("#apoyo-lista").innerHTML = l.map((x, i) => {
    const enlace = x.tipo === "enlace" && /^https:\/\//.test(x.valor);
    return `<div class="caja" style="margin:8px 0;padding:10px 12px"><b>${esc(x.nombre)}</b>${x.nota ? ` <span class="gris peq">${esc(WALLET_NOTES[x.nota] ? t(WALLET_NOTES[x.nota]) : x.nota)}</span>` : ""}
      <div style="display:flex;gap:8px;align-items:center;margin-top:6px">${enlace
        ? `<a href="${esc(x.valor)}" target="_blank" rel="noopener noreferrer">${esc(x.valor)}</a>`
        : `<code style="flex:1;overflow-wrap:anywhere;font-size:12px">${esc(x.valor)}</code><button class="btn chico" data-copiar="${i}">${esc(t("apoyo.copiar"))}</button>`}</div></div>`;
  }).join("");
}
$("#abrir-apoyo").onclick = e => { e.preventDefault(); pintarApoyo(); $("#apoyo").classList.remove("oculto"); };
$("#apoyo-cerrar").onclick = () => $("#apoyo").classList.add("oculto");
$("#apoyo").onclick = e => { if (e.target.id === "apoyo") $("#apoyo").classList.add("oculto"); };
document.addEventListener("click", async e => {
  const b = e.target.closest("[data-copiar]"); if (!b) return;
  const x = (INFO.apoyo || []).filter(x => x.nombre && x.valor)[+b.dataset.copiar];
  try { await navigator.clipboard.writeText(x.valor); b.textContent = t("apoyo.copiado"); } catch { /* sin portapapeles */ }
});
function abrirBienvenida() { pintarQbit(); $("#bienvenida").classList.remove("oculto"); $("#bv-buscar").focus(); }
function cerrarBienvenida(destino) {
  $("#bienvenida").classList.add("oculto"); localStorage.setItem("bienvenida_vista", "1");
  if (destino) location.hash = destino;
}
$("#bv-cerrar").onclick = () => cerrarBienvenida();
$("#bv-ajustes").onclick = () => cerrarBienvenida("#settings");
$("#bv-buscar").onclick = () => { cerrarBienvenida("#search"); $("#q").focus(); };
$("#bienvenida").addEventListener("click", e => { if (e.target.id === "bienvenida") cerrarBienvenida(); });
$("#ayuda").onclick = abrirBienvenida;
$("#aj-guia").onclick = abrirBienvenida;
document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("#bienvenida").classList.contains("oculto")) cerrarBienvenida(); });

/* ================================================================ inicio */
$("#idioma").onchange = () => {
  LANG = $("#idioma").value; localStorage.setItem("idioma", LANG); NOMBRES_IDIOMA = null;
  traducirPagina(); pintarEstado(); pintarQbit(); aplicarTema(); ajustarBarra();
  if (ultimaBusqueda) { pintarFacetas(ultimaBusqueda); pintarResultados(); }
  ir();
};
function pintarEstado() {
  const ok = INFO.servidor_ok !== false;
  $("#estado").innerHTML = `<span class="punto ${ok ? "ok" : "mal"}"></span><span class="txt">` + esc(ok ? (INFO.registros ? t("estado.archivos", {n: miles(INFO.registros)}) : t("estado.conectando")) : t("estado.sin")) + "</span>";
  $("#estado").title = $("#estado").textContent; $("#estado").classList.toggle("mal", !ok);
  pintarQbit();
}
async function iniciar() {
  const opened = INFO.local ? openApp() : null;  // the app does not wait for the catalog: «+ Want» and the menu are there from the start
  await readInfo();
  if (opened) await opened;
  else if (INFO.local) await openApp();
  else ir();
}
/** What the catalog says about itself. While it does not answer, it is asked again every minute. */
async function readInfo() {
  try { INFO = await api("/api/info"); } catch (e) { INFO = {...INFO, local:true, servidor_ok:false, servidor_error:e.message}; }  // Downloads and «+ Want» never go away for this
  pintarApoyo(); showLocal();
  document.title = INFO.nombre || "The Last Shelf";
  { const m = document.title.match(/^(.*?)\s*\((.+)\)$/);  // «Nombre (muestra)» -> nombre + etiqueta pequeña
    $("#nombre").innerHTML = m ? `${esc(m[1])}<small>${esc(m[2])}</small>` : esc(document.title); }
  pintarEstado(); paintDamaged(); ajustarBarra();
  if (!SEARCHES) {
    if (INFO.servidor_ok === false) $("#resultados").innerHTML = `<div class="vacio">${esc(t("sin_servidor"))}<br><span class="peq">${esc(trMsg(INFO.servidor_error))}</span><br><a href="#settings">${esc(t("revisar_ajustes"))}</a></div>`;
    else pintarInicio();
  }
  clearTimeout(readInfo.next);
  if (INFO.servidor_ok === false) readInfo.next = setTimeout(readInfo, 60000);
}
const catalogIsBack = () => { if (INFO.servidor_ok === false) readInfo(); };  // it has just answered something else
const showLocal = () => document.querySelectorAll(".local").forEach(x => x.classList.toggle("oculto", !INFO.local));
/** What the page needs from the app itself, whatever the catalog does. */
async function openApp() {
  showLocal(); ajustarBarra();
  LISTAS = await api("/api/lists").catch(() => LISTAS);
  ir();
  if (!localStorage.getItem("bienvenida_vista") && !$(".get-list") && !SEARCHES && /^(#search)?$/.test(location.hash)) abrirBienvenida();
  pintarVelCab(); clearInterval(iniciar.tVel); iniciar.tVel = setInterval(pintarVelCab, 5000);  // iniciar() se vuelve a llamar al guardar Ajustes
  checkUpdate().catch(() => {}); askOutside();
  if (!enDescargas()) await revisarQbit(); // en Descargas ya lo consulta refrescarD
  else await revisarMetodo();
}
/** The torrents that you already shared by yourself: they are only in the stats if you say yes. Asked once; it is also in Settings. */
async function askOutside() {
  const {ask} = await api("/api/outside").catch(() => ({})), bar = $("#outside-bar"); if (!ask) return;
  bar.querySelector("span").textContent = tn("outside.ask", ask); bar.classList.remove("oculto");
  await api("/api/config", {stats_outside_asked: true}).catch(() => {});
}
$("#outside-bar").addEventListener("click", async e => {
  const b = e.target.closest("button"); if (!b) return;
  try { await api("/api/config", {stats_outside: !!b.value}); } catch (err) { return aviso(err.message); }
  $("#outside-bar").classList.add("oculto"); aviso(t(b.value ? "outside.ok" : "outside.left"));
  if (!unsaved("ajustes")) $("#c-stats_outside").checked = !!b.value;
});
/** A file of the app was damaged (a power cut, a full disk): which one, and whether a copy could be used. */
function paintDamaged() {
  const bar = $("#damaged-bar"), list = INFO.damaged || [];
  bar.classList.toggle("oculto", !list.length);
  bar.querySelector("span").textContent = list.map(x => t(x.recovered ? "damaged.back" : "damaged.lost", {f: t("damaged." + x.file), b: x.kept})).join(" ");
  bar.querySelector("button").onclick = async () => { INFO.damaged = []; paintDamaged(); api("/api/damaged", {kept: list.map(x => x.kept)}).catch(() => {}); };
}
/* cabecera en una fila si cabe; si no, el menú pasa a una fila propia debajo (depende del idioma, la pastilla y la velocidad) */
function ajustarBarra() {
  const b = $(".barra"), l = $(".logo"), abajo = e => e.offsetTop >= l.offsetTop + l.offsetHeight;
  b.classList.remove("dos");
  if (abajo($("#nav")) || abajo($(".derecha"))) b.classList.add("dos");
}
{ const ro = new ResizeObserver(() => requestAnimationFrame(ajustarBarra)); ro.observe($(".derecha")); ro.observe($(".logo")); }
addEventListener("resize", ajustarBarra);
/* tema: auto (sigue al sistema) → oscuro → claro */
const TEMAS = ["auto", "oscuro", "claro"];
let TEMA = localStorage.getItem("tema") || "auto";
const mqOscuro = matchMedia("(prefers-color-scheme: dark)");
function aplicarTema() {
  const oscuro = TEMA === "oscuro" || (TEMA === "auto" && mqOscuro.matches);
  document.documentElement.dataset.tema = oscuro ? "oscuro" : "claro";
  $("#tema").innerHTML = ico(TEMA === "auto" ? "auto" : oscuro ? "moon" : "sun");
  $("#tema").title = t("tema." + TEMA);
}
$("#tema").onclick = () => { TEMA = TEMAS[(TEMAS.indexOf(TEMA) + 1) % 3]; localStorage.setItem("tema", TEMA); aplicarTema(); };
mqOscuro.addEventListener("change", aplicarTema);
aplicarTema();
$("#vista").value = localStorage.getItem("vista") || "lista";
traducirPagina();
iniciar();
