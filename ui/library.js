/* ================================================================ mis libros */
let MIS = [], MIS_CARPETAS = [], VISTA_MIS = localStorage.getItem("vista_mis") || "estante";
const LEGIBLE = new Set(["epub", "pdf", "cbz", "txt", "fb2", "html", "htm", "jpg", "jpeg", "png", "gif", "webp"]);
let MIS_V = null, MIS_L = null, MIS_N = 120, tMis = 0;
async function cargarMis(fresca) {
  clearTimeout(tMis);
  if (!MIS.length) $("#mis-lista").innerHTML = cargandoHtml("cargando");
  let r;
  try { r = await api("/api/library" + (fresca ? "?fresh=1" : "")); }
  catch (e) { if (!MIS.length) $("#mis-lista").innerHTML = `<div class="vacio">${esc(e.message)}<br><a href="#settings">${esc(t("revisar_ajustes"))}</a></div>`; else aviso(e.message); return; }
  MIS_CARPETAS = r.carpetas || []; pintarCarpetas();
  $("#mis-avisos").innerHTML = (r.avisos || []).map(a => `<div class="aviso">${esc(trMsg(a))}</div>`).join("") + `<div class="aviso oculto" id="mis-revisando"></div>`;
  const cambio = r.v !== MIS_V || MIS_L !== LANG || MIS.length !== r.libros.length || !$("#mis-lista").querySelector(".libro,.res,.vacio:not(:has(.girando))");
  MIS = r.libros; MIS_V = r.v; MIS_L = LANG;
  if (cambio) {
    const fs = [...new Set(MIS.map(x => x.formato).filter(Boolean))].sort();
    const sel = $("#mis-formato").value;
    $("#mis-formato").innerHTML = `<option value="">${esc(t("mis.f.todo"))}</option>` + fs.map(f => `<option value="${esc(f)}">${esc(f.toUpperCase())}</option>`).join("");
    $("#mis-formato").value = fs.includes(sel) ? sel : "";
    pintarMis(true);
  }
  if (r.revisando) seguirMis(r, Date.now());
}
/* La revisión sigue por detrás: se enseña el avance y al acabar se trae la lista nueva */
function seguirMis(r, t0) {
  const c = $("#mis-revisando");
  if (c && Date.now() - t0 > 2500 && r.total) { c.classList.remove("oculto"); c.textContent = t("mis.revisando", {a: miles(r.hechos), b: miles(r.total)}); }
  clearTimeout(tMis);
  tMis = setTimeout(async () => {
    if ($("#p-mis").classList.contains("oculto")) return;
    const x = await api("/api/library?status=1").catch(() => null); if (!x) return;
    if (x.revisando) return seguirMis(x, t0);
    if (c) c.classList.add("oculto");
    if (x.v !== MIS_V) cargarMis();
  }, 1000);
}
const enCamino = x => x.origen === "donado" && x.progreso < 1;  // de un torrent completo que aún baja
function misFiltrados() {
  const q = norm($("#mis-filtro").value), o = $("#mis-origen").value, f = $("#mis-formato").value, e = $("#mis-estado").value, mo = $("#mis-motivo").value;
  return MIS.filter(x => (o || e === "bajando" || mo || !enCamino(x)) && (!q || (x._n ??= norm([x.archivo, x.libro?.titulo, x.libro?.autor, x.ruta].join(" "))).includes(q))
    && (!o || x.origen === o) && (!mo || x.motivo === mo) && (!f || x.formato === f) && (!e || (e === "listo") === (x.progreso >= 1)));
}
function pintarMis(conservar) {
  if (conservar !== true) MIS_N = 120;
  document.querySelectorAll("[data-vista-mis]").forEach(b => b.classList.toggle("activo", b.dataset.vistaMis === VISTA_MIS));
  const ls = misFiltrados();
  const mios = MIS.filter(x => !enCamino(x)), vienen = MIS.length - mios.length;
  const listos = mios.filter(x => x.progreso >= 1).length, bytes = mios.reduce((a, x) => a + x.tamano, 0);
  $("#mis-resumen").textContent = (mios.length ? t("mis.resumen", {n: miles(mios.length), b: humano(bytes), l: miles(listos), f: miles(mios.length - listos)}) : "") + (vienen ? " " + t("mis.donando", {n: miles(vienen)}) : "");
  if (!MIS.length) { $("#mis-lista").innerHTML = vacioHtml("📖", t("mis.vacio"), `<a class="btn chico pri" href="#search">${esc(t("ir.buscar"))}</a><a class="btn chico" href="#download">${esc(t("ir.descargar"))}</a>`); return; }
  if (!ls.length) { $("#mis-lista").innerHTML = vacioHtml("🔍", esc(t("mis.nada"))); return; }
  pedirApoyo(listos);
  const vista = ls.slice(0, MIS_N);
  const datos = x => x.libro || {extension: x.formato, titulo: x.archivo.replace(/\.[^.]+$/, ""), md5: ""};
  const btnGuardar = (x, corto) => x.progreso >= 1 && x.existe
    ? `<a class="btn chico" href="/save/${encodeURIComponent(x.id)}" download title="${esc(t("mis.guardar"))}">${corto ? "⬇" : esc(t("mis.guardar"))}</a>` : "";
  const btnLeer = x => `<button class="btn chico pri" data-leer="${x.id}" ${x.progreso >= 1 && x.existe ? "" : "disabled"}>${esc(t(LEGIBLE.has(x.formato) ? "mis.leer" : "mis.abrir"))}</button>`;
  if (VISTA_MIS === "estante") {
    $("#mis-lista").innerHTML = `<div class="estante">${vista.map(x => {
      const l = datos(x);
      return `<div class="libro"><div class="tapa" data-leer="${x.id}" title="${esc(x.ruta)}">${x.progreso < 1 ? `<span class="sello bajando">${Math.floor(x.progreso * 100)}%</span>` : `<span class="sello">${esc(x.formato)}</span>`}
        ${tapa(x.existe && x.progreso >= 1 && /^(epub|cbz|fb2|mobi|azw3?|prc)$/.test(x.formato) ? {...l, _local: "/api/file-cover/" + x.id} : l).replace(/^<div class="tapa">|<\/div>$/g, "")}</div>
        <div class="t" title="${esc(l.titulo)}">${l.md5 ? `<a href="#book/${l.md5}">${esc(l.titulo)}</a>` : esc(l.titulo)}</div>
        <div class="a">${esc(l.autor || "\u00a0")}</div>
        <div class="bot">${btnLeer(x)}${btnGuardar(x, true)}<button class="btn chico" data-carpeta="${x.id}" title="${esc(t("mis.carpeta"))}" ${x.existe ? "" : "disabled"}>📁</button></div></div>`;
    }).join("")}</div>`;
  } else {
    $("#mis-lista").innerHTML = vista.map(x => {
      const l = datos(x);
      const est = x.progreso >= 1 ? `<span class="chip verde">${esc(t("mis.listo"))}</span>` : `<span class="chip ambar">${esc(t("mis.bajando", {p: Math.floor(x.progreso * 100)}))}</span>`;
      const origen = x.origen === "carpeta" ? `📁 ${esc(t("mis.o.carpetas"))}` : x.origen === "piezas" ? `🧩 ${esc(t("mis.o.piezas"))}${x.extra ? ` <span class="chip">${esc(t("mis.extra"))}</span>` : ""}`
        : x.origen === "donado" ? `💚 ${esc(t("mis.o.donado"))} · ${esc(x.torrent || "")}` : `🧲 ${esc(x.torrent || "qBittorrent")}`;
      return `<div class="res">${tapa(x.existe && x.progreso >= 1 && /^(epub|cbz|fb2|mobi|azw3?|prc)$/.test(x.formato) ? {...l, _local: "/api/file-cover/" + x.id} : l, l.md5 ? "#book/" + l.md5 : "")}<div class="cuerpo"><div>
        <div class="ruta" title="${esc(x.ruta)}">${rutaCorta(x.ruta)}</div>
        ${l.md5 ? `<a class="tit" href="#book/${l.md5}">${esc(l.titulo)}</a>` : `<span class="tit">${esc(l.titulo)}</span>`}
        ${l.autor ? `<div class="linea">👤 ${esc(l.autor)}</div>` : ""}</div>
        <div class="abajo">${x.libro ? filaAbajo(l) : esc(x.formato.toUpperCase() + " · " + humano(x.tamano))} ${est}</div>
        <div class="peq gris" style="margin-top:4px">${origen}</div></div>
        <div class="acc">${btnLeer(x)}${btnGuardar(x)}
        ${LEGIBLE.has(x.formato) ? `<button class="btn chico" data-externo="${x.id}" ${x.existe ? "" : "disabled"}>${esc(t("mis.abrir_con"))}</button>` : ""}
        <button class="btn chico" data-carpeta="${x.id}" ${x.existe ? "" : "disabled"}>${esc(t("mis.carpeta"))}</button></div></div>`;
    }).join("");
  }
  MIS_VISTOS = ls.length;
}
function pintarCarpetas() {
  $("#mis-carpetas-lista").innerHTML = MIS_CARPETAS.length ? MIS_CARPETAS.map(c =>
    `<div class="carpeta-fila">📁 <code>${esc(c)}</code><button class="x" data-quitar-carpeta="${esc(c)}" title="${esc(t("quitar"))}">×</button></div>`).join("")
    : `<p class="gris peq">${esc(t("mis.carpetas.ninguna"))}</p>`;
}
/* Con miles de libros no se pintan todos: salen más al bajar */
let MIS_VISTOS = 0, tFiltro = 0;
window.addEventListener("scroll", () => {
  if ($("#p-mis").classList.contains("oculto") || MIS_N >= MIS_VISTOS) return;
  if (innerHeight + scrollY > document.documentElement.scrollHeight - 900) { MIS_N += 120; pintarMis(true); }
}, {passive: true});
["#mis-origen", "#mis-motivo", "#mis-formato", "#mis-estado"].forEach(id => $(id).onchange = pintarMis);
$("#mis-filtro").oninput = () => { clearTimeout(tFiltro); tFiltro = setTimeout(pintarMis, 150); };
$("#mis-recargar").onclick = () => cargarMis(true);
$("#mis-carpetas-btn").onclick = () => $("#mis-carpetas").classList.toggle("oculto");
document.querySelectorAll("[data-vista-mis]").forEach(b => b.onclick = () => { VISTA_MIS = b.dataset.vistaMis; localStorage.setItem("vista_mis", VISTA_MIS); pintarMis(); });
$("#mis-carpeta-add").onclick = async () => {
  try { MIS_CARPETAS = (await api("/api/folders", {carpeta: $("#mis-carpeta-nueva").value})).carpetas; $("#mis-carpeta-nueva").value = ""; cargarMis(true); }
  catch (e) { aviso(e.message); }
};
$("#mis-carpetas-lista").onclick = async e => {
  const b = e.target.closest("[data-quitar-carpeta]"); if (!b) return;
  MIS_CARPETAS = (await api("/api/folders", {carpeta: b.dataset.quitarCarpeta, accion: "quitar"})).carpetas; cargarMis(true);
};
$("#mis-csv").onclick = () => {
  const cols = ["titulo", "autor", "anio", "idiomas", "formato", "tamano", "md5", "origen", "ruta"];
  const q = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const filas = misFiltrados().map(x => { const l = x.libro || {}; return [l.titulo || x.archivo, l.autor, l.anio, l.idiomas, x.formato, x.tamano, l.md5, x.origen, x.ruta].map(q).join(","); });
  const blob = new Blob(["\ufeff" + cols.join(",") + "\n" + filas.join("\n")], {type: "text/csv"});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "mis_libros.csv"; a.click();
};
$("#mis-renombrar").onclick = async () => {
  try { await api("/api/rename", {}); } catch (e) { return aviso(e.message); }
  aviso(t("mis.renombrando"));
  for (let i = 0; i < 120; i++) {
    await new Promise(r => setTimeout(r, 1000));
    const x = await api("/api/task").catch(() => null);
    if (x && x.fin) { aviso(trMsg((x.log || []).slice(-1)[0]) || t("listo")); break; }
  }
  cargarMis();
};
const porId = id => MIS.find(x => x.id === id);
async function abrirFuera(id, carpeta) {
  const x = porId(id); if (!x) return;
  try { await api("/api/open", {ruta: x.ruta, carpeta}); } catch (err) { aviso(err.message); }
}
$("#mis-lista").onclick = e => {
  const l = e.target.closest("[data-leer]"); if (l && !l.disabled) { e.preventDefault(); return leer(l.dataset.leer); }
  const c = e.target.closest("[data-carpeta]"); if (c) return abrirFuera(c.dataset.carpeta, true);
  const x = e.target.closest("[data-externo]"); if (x) return abrirFuera(x.dataset.externo, false);
};
