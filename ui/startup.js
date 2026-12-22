/* ================================================================ estado de qBittorrent (pastilla) y guía rápida */
let QBIT = null; // null = sin comprobar; {ok, v}
function marcarQbit(ok, v) { QBIT = {ok, v}; pintarQbit(); }
let METODO = null;  // {elegido, activo, qbit, qbit_usado, carpeta} según el programa
async function revisarMetodo() {
  const m = await api("/api/method").catch(() => null);
  if (!m) return METODO;
  METODO = m;
  const propio = m.activo === "engine";
  localStorage.setItem("metodo", m.activo);
  if (propio !== MOTOR_PROPIO) { MOTOR_PROPIO = propio; traducirPagina(); if (!ultimaBusqueda) pintarInicio(); }
  pintarQbit();
  return m;
}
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
    return;
  }
  const ok = !!(QBIT && QBIT.ok), mal = !!(QBIT && !QBIT.ok), p = $("#estado-qbit");
  p.classList.toggle("ok", ok); p.classList.toggle("mal", mal);
  p.querySelector(".txt").textContent = ok || mal ? "qBittorrent" : t("qb.revisando"); // el color dice el estado; el detalle va en el title
  p.title = ok ? t("qb.ok") + ". " + t("qb.ok.tt", {v: QBIT.v || ""}) : mal ? t("qb.mal") + ". " + t("qb.mal.tt") : "";
  p.setAttribute("aria-label", p.title || t("qb.revisando"));
  p.href = ok ? "#download" : "#settings";
  document.querySelectorAll(".pasos li.qb").forEach(li => li.classList.toggle("hecho", ok));
  $("#bv-qbit").innerHTML = ok ? `<span class="chip verde">✓ ${esc(t("qb.ok"))}</span>` : mal ? `<span class="chip rojo">${esc(t("qb.mal"))}</span>` : "";
}
function pedirApoyo(listos) {
  let visto = false; try { visto = localStorage.getItem("apoyo_pedido") === "1"; } catch (_) {}
  const caja = $("#apoyo-mis");
  if (visto || listos < 20 || !(INFO.apoyo || []).length) { if (caja) caja.remove(); return; }
  if (caja) return;
  $("#mis-resumen").insertAdjacentHTML("afterend", `<div id="apoyo-mis" class="caja" style="margin:10px 0;padding:10px 14px;display:flex;gap:12px;align-items:center;flex-wrap:wrap">
    <span>💜 ${esc(t("apoyo.pedir", {n: miles(listos)}))}</span><span style="flex:1"></span>
    <button class="btn chico pri" id="apoyo-mis-si">${esc(t("apoyo.enlace"))}</button><button class="btn chico" id="apoyo-mis-no">${esc(t("apoyo.luego"))}</button></div>`);
  const cerrar = () => { try { localStorage.setItem("apoyo_pedido", "1"); } catch (_) {} $("#apoyo-mis")?.remove(); };
  $("#apoyo-mis-si").onclick = () => { cerrar(); pintarApoyo(); $("#apoyo").classList.remove("oculto"); };
  $("#apoyo-mis-no").onclick = cerrar;
}
function pintarApoyo() {
  const l = (INFO.apoyo || []).filter(x => x.nombre && x.valor);
  $("#pie-apoyo").classList.toggle("oculto", !l.length);
  $("#apoyo-lista").innerHTML = l.map((x, i) => {
    const enlace = x.tipo === "enlace" && /^https:\/\//.test(x.valor);
    return `<div class="caja" style="margin:8px 0;padding:10px 12px"><b>${esc(x.nombre)}</b>${x.nota ? ` <span class="gris peq">${esc(x.nota)}</span>` : ""}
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
  traducirPagina(); pintarEstado(); pintarQbit();
  if (ultimaBusqueda) { pintarFacetas(ultimaBusqueda); pintarResultados(); }
  ir();
};
function pintarEstado() {
  const ok = INFO.servidor_ok !== false;
  $("#estado").innerHTML = `<span class="punto ${ok ? "ok" : "mal"}"></span><span class="txt">` + esc(ok ? (INFO.registros ? t("estado.archivos", {n: miles(INFO.registros)}) : t("estado.conectando")) : t("estado.sin")) + "</span>";
  $("#estado").title = $("#estado").textContent; $("#estado").classList.toggle("mal", !ok);
}
async function iniciar() {
  try { INFO = await api("/api/info"); } catch (e) { INFO = {local:false, servidor_ok:false, servidor_error:e.message}; }
  pintarApoyo();
  document.querySelectorAll(".local").forEach(x => x.classList.toggle("oculto", !INFO.local));
  document.title = INFO.nombre || "The Last Shelf";
  { const m = document.title.match(/^(.*?)\s*\((.+)\)$/);  // «Nombre (muestra)» -> nombre + etiqueta pequeña
    $("#nombre").innerHTML = m ? `${esc(m[1])}<small>${esc(m[2])}</small>` : esc(document.title); }
  pintarEstado();
  if (INFO.servidor_ok === false) $("#resultados").innerHTML = `<div class="vacio">${esc(t("sin_servidor"))}<br><span class="peq">${esc(INFO.servidor_error || "")}</span><br><a href="#settings">${esc(t("revisar_ajustes"))}</a></div>`;
  if (INFO.local) LISTAS = await api("/api/lists").catch(() => LISTAS);
  ir();
  if (INFO.local) {
    checkUpdate().catch(() => {});
    if (location.hash.slice(1).split("/")[0] !== "download") await revisarQbit(); // en Descargar ya lo consulta estadoQbit
    else await revisarMetodo();
    if (!localStorage.getItem("bienvenida_vista")) abrirBienvenida();
  }
}
/* tema: auto (sigue al sistema) → oscuro → claro */
const TEMAS = ["auto", "oscuro", "claro"];
let TEMA = localStorage.getItem("tema") || "auto";
const mqOscuro = matchMedia("(prefers-color-scheme: dark)");
function aplicarTema() {
  const oscuro = TEMA === "oscuro" || (TEMA === "auto" && mqOscuro.matches);
  document.documentElement.dataset.tema = oscuro ? "oscuro" : "claro";
  $("#tema").textContent = TEMA === "auto" ? "◐" : oscuro ? "🌙" : "☀";
  $("#tema").title = {auto: "Auto", oscuro: "🌙", claro: "☀"}[TEMA];
}
$("#tema").onclick = () => { TEMA = TEMAS[(TEMAS.indexOf(TEMA) + 1) % 3]; localStorage.setItem("tema", TEMA); aplicarTema(); };
mqOscuro.addEventListener("change", aplicarTema);
aplicarTema();
$("#vista").value = localStorage.getItem("vista") || "lista";
traducirPagina();
iniciar();
