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
  const cambio = r.v !== MIS_V || MIS_L !== LANG || MIS.length !== r.libros.length || !$("#mis-lista").querySelector(".libro,.t-marco,.vacio:not(:has(.girando))");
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
  if (c && Date.now() - t0 > 2500 && r.total) { c.classList.remove("oculto"); c.textContent = r.step === "titles" ? t("mis.titles") : t("mis.revisando", {a: miles(r.hechos), b: miles(r.total)}); }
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
  const extras = mios.filter(x => x.motivo === "extra").length;  // las mismas palabras que Descargas: «+N archivos vecinos…»
  $("#mis-extras").innerHTML = extras ? `<span class="chip">+${miles(extras)}</span> ${esc(t("p.m.extras"))}` : "";
  if (!MIS.length) { $("#mis-lista").innerHTML = vacioHtml("read", t("mis.vacio"), `<a class="btn chico pri" href="#search">${esc(t("ir.buscar"))}</a><a class="btn chico" href="#download">${esc(t("ir.descargar"))}</a>`); return; }
  if (!ls.length) { $("#mis-lista").innerHTML = vacioHtml("search", esc(t("mis.nada"))); return; }
  pedirApoyo(listos);
  const vista = ls.slice(0, MIS_N);
  const nombre = x => x.archivo.replace(/\.[^.]+$/, "");
  const datos = x => x.libro ? (x.libro.titulo ? x.libro : {...x.libro, titulo: nombre(x)}) : {extension: x.formato, titulo: nombre(x), md5: ""};
  const btnGuardar = (x, corto) => x.progreso >= 1 && x.existe
    ? `<a class="${corto ? "ib" : "btn chico"}" href="/save/${encodeURIComponent(x.id)}" download title="${esc(t("mis.guardar"))}" aria-label="${esc(t("mis.guardar"))}">${corto ? ico("down") : esc(t("mis.guardar"))}</a>` : "";
  const btnLeer = x => `<button class="btn chico pri" data-leer="${x.id}" ${x.progreso >= 1 && x.existe ? "" : "disabled"}>${esc(t(LEGIBLE.has(x.formato) ? "mis.leer" : "mis.abrir"))}</button>`;
  if (VISTA_MIS === "estante") {
    $("#mis-lista").innerHTML = `<div class="estante">${vista.map(x => {
      const l = datos(x);
      return `<div class="libro"><div class="tapa" data-leer="${x.id}" title="${esc(x.ruta)}">${x.progreso < 1 ? `<span class="sello bajando">${Math.floor(x.progreso * 100)}%</span>` : `<span class="sello">${esc(x.formato)}</span>`}
        ${tapa(x.existe && x.progreso >= 1 && /^(epub|cbz|fb2|mobi|azw3?|prc)$/.test(x.formato) ? {...l, _local: "/api/file-cover/" + x.id} : l).replace(/^<div class="tapa">|<\/div>$/g, "")}</div>
        <div class="t" title="${esc(l.titulo)}">${l.md5 ? `<a href="#book/${esc(l.md5)}">${esc(l.titulo)}</a>` : esc(l.titulo)}</div>
        <div class="a">${esc(l.autor || "\u00a0")}</div>
        <div class="bot">${btnLeer(x)}${btnGuardar(x, true)}<button class="ib" data-carpeta="${x.id}" title="${esc(t("mis.carpeta"))}" aria-label="${esc(t("mis.carpeta"))}" ${x.existe ? "" : "disabled"}>${ico("folder")}</button></div></div>`;
    }).join("")}</div>`;
  } else {
    MIS_VISTOS = 0; pintarTablaMis(ls, datos, btnGuardar); return;  // la tabla tiene su propio «Ver todos»
  }
  MIS_VISTOS = ls.length;
}
/* Vista de lista: tabla del kit. «No lo quiero» solo en los Extras (no borra el archivo). */
const md5Mis = x => (x.libro?.md5 || x.md5_calc || "").toLowerCase();
const MOTIVO_MIS = {quiero: "p.m.quiero", reglas: "p.m.reglas", extra: "p.m.extra", donado: "p.m.donado", carpeta: "p.m.carpeta"};
const ORIGEN_MIS = {carpeta: ["folder", "mis.o.carpetas"], piezas: ["puzzle", "mis.o.piezas"], motor: ["puzzle", "mis.o.motor"], donado: ["heart", "mis.o.donado"]};
const origenMis = x => ORIGEN_MIS[x.origen] ? t(ORIGEN_MIS[x.origen][1]) : (x.origen === "qbittorrent" ? "qBittorrent" : x.origen || "");
function pintarTablaMis(ls, datos, btnGuardar) {
  const no = new Set(Object.keys(LISTAS.no_quiero).map(m => m.toLowerCase()));
  const tit = x => datos(x).titulo || x.archivo;
  tablaOrdenable({id: "mis-lista", nombre: t("p.libros"), limite: 50, clave: x => x.id, filas: ls,
    cols: [
      {k: "t", titulo: t("tabla.titulo"), orden: x => norm(tit(x)), html: x => { const l = datos(x);
        return `<span class="corta" title="${esc(x.ruta)}">${l.md5 ? `<a href="#book/${esc(l.md5)}">${esc(tit(x))}</a>` : esc(tit(x))}</span>`; }},
      {k: "a", titulo: t("tabla.autor"), orden: x => norm(datos(x).autor), html: x => `<span class="corta" title="${esc(datos(x).autor || "")}">${esc(datos(x).autor || "")}</span>`},
      {k: "f", titulo: t("tabla.formato"), orden: x => x.formato || "", html: x => esc((x.formato || "").toUpperCase())},
      {k: "b", titulo: t("tabla.tamano"), num: true, orden: x => x.tamano || 0, html: x => x.progreso < 1 ? tam(x.tamano * x.progreso, x.tamano) : esc(humanoE(x.tamano || 0))},
      {k: "o", titulo: t("p.m.c.origen"), orden: x => norm(origenMis(x)), html: x => `<span class="corta" title="${esc(x.torrent || "")}">${ico((ORIGEN_MIS[x.origen] || ["magnet"])[0])} ${esc(origenMis(x))}</span>`},
      {k: "m", titulo: t("p.m.c.motivo"), orden: x => x.motivo || "", html: x => no.has(md5Mis(x)) ? estado("gris", t("btn.no.on")) : esc(t(MOTIVO_MIS[x.motivo] || "p.m.quiero"))},
      {k: "e", titulo: t("p.c.estado"), orden: x => x.progreso, html: x => x.progreso >= 1 ? estado("ok", t("mis.listo")) : estado("baja", t("mis.bajando", {p: Math.floor(x.progreso * 100)}))},
      {k: "x", titulo: "", clase: "mis-acc", html: x => `<button class="ib" data-leer="${x.id}" title="${esc(t(LEGIBLE.has(x.formato) ? "mis.leer" : "mis.abrir"))}" aria-label="${esc(t(LEGIBLE.has(x.formato) ? "mis.leer" : "mis.abrir"))}" ${x.progreso >= 1 && x.existe ? "" : "disabled"}>${ico("read")}</button>${btnGuardar(x, true)}<button class="ib" data-carpeta="${x.id}" title="${esc(t("mis.carpeta"))}" aria-label="${esc(t("mis.carpeta"))}" ${x.existe ? "" : "disabled"}>${ico("folder")}</button>${x.motivo === "extra" && md5Mis(x) && !no.has(md5Mis(x)) ? `<button class="ib" data-no-extra="${x.id}" title="${esc(t("p.no"))}" aria-label="${esc(t("p.no"))}">${ico("ban")}</button>` : ""}`},
    ]});
}
async function noQuieroExtra(id) {
  const x = porId(id); if (!x || !md5Mis(x)) return;
  const l = x.libro || {}, nombre = l.titulo || x.archivo;
  if (!(await confirmar(t("p.m.no.conf", {n: nombre})))) return;
  try { await setList(md5Mis(x), "no_quiero", true, [nombre, l.autor].filter(Boolean).join(" — ").slice(0, 120)); }
  catch (e) { return aviso(e.message); }
  aviso(t("p.ok.no")); pintarMis(true);
}
function pintarCarpetas() {
  $("#mis-carpetas-lista").innerHTML = MIS_CARPETAS.length ? MIS_CARPETAS.map(c =>
    `<div class="carpeta-fila">${ico("folder")} <code>${esc(c)}</code><button class="x" data-quitar-carpeta="${esc(c)}" title="${esc(t("quitar"))}">×</button></div>`).join("")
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
$("#mis-carpetas-btn").onclick = () => { $("#mis-carpetas").classList.toggle("oculto"); paintMine(); };
// share the books in your folders, from where they are
let tMine = 0;
async function paintMine() {
  clearTimeout(tMine);
  if ($("#mis-carpetas").classList.contains("oculto") || $("#p-mis").classList.contains("oculto")) return;
  const s = await api("/api/share-mine").catch(() => null), k = await api("/api/task").catch(() => null);
  if (!s || !k) { tMine = setTimeout(paintMine, 5000); return; }
  $("#share-mine").classList.toggle("oculto", !s.folders && !s.on);
  const step = k.nombre === "Share my folders" ? (k.datos || {}).mine : null, busy = k.activa && step, n = x => Number(x || 0).toLocaleString();
  const lines = [], c = s.scan;
  if (busy && step.of !== undefined) lines.push(t({read: "sm.read", find: "sm.find", torrents: "sm.torrents", start: "sm.start_"}[step.step], {n: n(step.done), m: n(step.of)}));
  else if (k.nombre === "Share my folders" && k.fin === "error") lines.push(trMsg((k.log[k.log.length - 1] || "").replace(/^ERROR: /, "")));
  if (s.on) {
    lines.push(t("sm.on", {b: n(s.books), s: humano(s.shared), t: n(s.torrents)}));
    if (s.checking) lines.push(t("sm.checking", {n: n(s.checking)}));
    if (s.edges_left) lines.push(t("sm.left_", {x: humano(s.edges_left)}));
    if (s.missing) lines.push(t("sm.missing", {n: n(s.missing)}));
    if (s.peers) lines.push(t("sm.up", {u: humano(s.up), p: n(s.peers)}));
  } else if (!busy && c && c.step === "ready") {
    lines.push(t(c.can ? "sm.ready" : "sm.none", {c: n(c.can), b: n(c.books)}));
    if (c.can) lines.push(c.edges ? t("sm.edges", {x: humano(c.edges)}) : t("sm.noedges"));
    if (c.small) lines.push(t("sm.small", {n: n(c.small)}));
    if (c.silent) lines.push(t("sm.silent", {n: n(c.silent)}));
    if (c.left_out) lines.push(t("sm.left", {n: n(c.left_out)}));
  }
  $("#sm-state").innerHTML = lines.map(x => `<p style="margin:4px 0">${esc(x)}</p>`).join("");
  const can = !s.on && c && c.step === "ready" && c.can;
  $("#sm-go").dataset.do = s.on ? "stop" : can ? "start" : "scan"; $("#sm-go").textContent = t(s.on ? "sm.stop" : can ? "sm.start" : "sm.scan");
  $("#sm-go").classList.toggle("pri", !s.on); $("#sm-scan").classList.toggle("oculto", !can); $("#sm-scan").textContent = t("sm.again");
  $("#sm-go").disabled = $("#sm-scan").disabled = !!k.activa;
  tMine = setTimeout(paintMine, busy ? 1500 : 5000);
}
$("#sm-go").onclick = $("#sm-scan").onclick = async ev => {
  const what = ev.target.id === "sm-scan" ? "scan" : ev.target.dataset.do; $("#sm-msg").textContent = "";
  if (what === "stop" && !(await confirmar(t("sm.stopq")))) return;
  ev.target.disabled = true;
  try { await api("/api/share-mine", {action: what}); } catch (e) { $("#sm-msg").textContent = e.message; }
  setTimeout(paintMine, 300);
};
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
  const n = e.target.closest("[data-no-extra]"); if (n) return noQuieroExtra(n.dataset.noExtra);
};
