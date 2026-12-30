/* ================================================================ búsqueda */
const PESTANAS = {
  todo: [], articulos: ["journal_article"], comics: ["book_comic", "magazine"],
  libros: ["book_nonfiction", "book_fiction", "book_unknown", "audiobook"],
};
function pintarInicio() {
  if (INFO.servidor_ok === false) return;
  const ejemplos = ["Asimov", "Cervantes", "historia", "python"];
  $("#resultados").innerHTML = `<div class="portada-inicio"><b>${esc(INFO.registros ? t("buscar.inicio.t", {n: miles(INFO.registros)}) : t("buscar.inicio.t0"))}</b>${esc(t("buscar.inicio"))}
    <ol class="inicio-pasos"><li><i>1</i>${esc(t("inicio.p1"))}</li><li><i>2</i>${esc(t("inicio.p2"))}</li><li><i>3</i>${esc(t("inicio.p3"))}</li></ol>
    <div class="ejemplos"><span>${esc(t("inicio.ejemplos"))}</span>${ejemplos.map(x => `<button type="button" data-ejemplo="${esc(x)}">${esc(x)}</button>`).join("")}</div></div>`;
}
$("#resultados").addEventListener("click", e => {
  if (e.target.closest("[data-limpiar]")) { limpiarFacetas(); buscar(1, true); return; }
  const b = e.target.closest("[data-ejemplo]"); if (!b) return;
  $("#q").value = b.dataset.ejemplo; limpiarFacetas(); buscar(1);
});
function parametros(pagina) {
  const p = new URLSearchParams();
  const v = id => $(id).value.trim();
  if (v("#q")) p.set("q", v("#q"));
  for (const k of ["autor","titulo","serie","editorial"]) if (v("#a-" + k)) p.set(k, v("#a-" + k));
  const isbn = v("#a-isbn").replace(/[\s-]/g, "");
  if (isbn) p.set(/^[0-9a-f]{32}$/i.test(isbn) ? "md5" : "isbn", isbn);
  for (const k of ["tipo","idioma","formato","coleccion"]) {
    let sel = [...document.querySelectorAll(`aside input[data-k=${k}]:checked`)].map(x => x.value);
    if (k === "tipo" && !sel.length) sel = PESTANAS[PESTANA];
    if (sel.length) p.set(k, sel.join(","));
  }
  if (p.has("coleccion") && document.querySelector("aside input[data-k=only]:checked")) p.set("only", "1");
  p.set("orden", $("#orden").value);
  p.set("pagina", pagina || 1);
  return p;
}
let SEARCHES = 0;  // the answer of a search that is no longer the last one is thrown away
async function buscar(pagina, mantenerFacetas) {
  const p = parametros(pagina);
  if (![...p.keys()].some(k => !["orden","pagina","tipo"].includes(k))) { if (!SEARCHES) { $("#q").focus(); aviso(t("search.empty")); } return; }
  const marks = [...document.querySelectorAll("#facetas input:checked")].map(x => [x.dataset.k, x.value]);
  sessionStorage.setItem("search", JSON.stringify({boxes: Object.fromEntries(SEARCH_BOXES.map(id => [id, $(id).value])), tab: PESTANA, page: pagina || 1, marks}));
  return runSearch(p, mantenerFacetas);
}
/** A question to the catalog that can be given up: after a few seconds it says so and offers to stop. Asking again gives up the one before. */
function patient(box, id, again) {
  const stop = new AbortController(); patient[id]?.abort(); patient[id] = stop;
  const slow = setTimeout(() => {
    box.querySelector(".vacio")?.insertAdjacentHTML("beforeend", `<div class="peq">${esc(t("slow.p"))}</div><div class="fila"><button class="btn" type="button" data-give-up>${esc(t("kit.cancelar"))}</button></div>`);
    const b = box.querySelector("[data-give-up]");
    if (b) b.onclick = () => { stop.abort(); failed(box, t("slow.stopped"), again); };
  }, 5000);
  return {signal: stop.signal, done: () => clearTimeout(slow)};
}
function failed(box, text, again) {
  box.innerHTML = `<div class="vacio">${esc(text)}<div class="fila"><button class="btn" type="button" data-again>${esc(t("again"))}</button></div></div>`;
  box.querySelector("[data-again]").onclick = again;
}
const SEARCH_BOXES = ["#q", "#a-autor", "#a-titulo", "#a-serie", "#a-editorial", "#a-isbn", "#orden"];
/** After reloading the page: the same search, with its filters and its page. Returns false if there was none. */
function searchAgain() {
  let s; try { s = JSON.parse(sessionStorage.getItem("search")); } catch { /* not ours */ }
  if (!s || !s.boxes) return false;
  for (const id of SEARCH_BOXES) $(id).value = s.boxes[id] ?? "";
  if (SEARCH_BOXES.some(id => id.startsWith("#a-") && s.boxes[id])) $("#avanzada").classList.remove("oculto");
  if (s.tab in PESTANAS) { PESTANA = s.tab; document.querySelectorAll("#pestanas button").forEach(b => b.classList.toggle("activo", b.dataset.pest === PESTANA)); }
  (async () => {
    await buscar(1);
    if (!ultimaBusqueda || !s.marks.length && s.page === 1) return;
    for (const [k, v] of s.marks) { const box = [...document.querySelectorAll("#facetas input")].find(x => x.dataset.k === k && x.value === v); if (box) box.checked = true; }
    syncOnly(); buscar(s.page, true);
  })();
  return true;
}
async function runSearch(p, keepFilters) {
  const turn = ++SEARCHES, box = $("#resultados"), again = () => runSearch(p, keepFilters);
  ultimaBusqueda = null; $("#cuenta").textContent = ""; $("#paginas").innerHTML = ""; paintWantPage();  // nothing of the search before stays with the new one
  box.innerHTML = cargandoHtml("buscar.buscando");
  const wait = patient(box, "search", again);
  try {
    const r = await call("/api/search?" + p, undefined, wait.signal);
    if (turn !== SEARCHES) return;
    ultimaBusqueda = r;
    if (!keepFilters) pintarFacetas(r);
    pintarResultados(); catalogIsBack();
  } catch (e) {
    if (turn !== SEARCHES || wait.signal.aborted) return;
    if (!keepFilters) pintarFacetas({});
    failed(box, e.message, again);
  } finally { wait.done(); }
}
function pintarResultados() {
  const r = ultimaBusqueda; if (!r) return;
  $("#cuenta").textContent = r.total ? t("buscar.cuenta", {n: miles(r.total) + (r.tope ? "+" : ""), ms: r.ms}) : "";
  if (!r.resultados.length) $("#resultados").innerHTML = vacioHtml("search", esc(t("buscar.sin")),
    document.querySelector("aside input:checked") ? `<button class="btn chico" type="button" data-limpiar>${esc(t("p.b.limpiar"))}</button>` : "");
  else if ($("#vista").value === "tabla") tablaResultados(r.resultados);
  else $("#resultados").innerHTML = r.resultados.map(filaResultado).join("");
  paintWantPage();
  insigniasComunidad();
  const np = Math.ceil(r.total / r.por_pagina);
  $("#paginas").innerHTML = np > 1 ? Array.from({length: Math.min(np, 40)}, (_, i) =>
    `<button class="btn chico ${i + 1 === r.pagina ? "pri" : ""}" data-pag="${i + 1}">${i + 1}</button>`).join("") : "";
}
/* «+ Want these»: the books of this page that you have not marked and that can be downloaded */
const toWant = () => (ultimaBusqueda?.resultados || []).filter(l => l.md5 && l.en_torrent && LISTAS.quiero[l.md5] === undefined && LISTAS.no_quiero[l.md5] === undefined).map(l => l.md5);
function paintWantPage() {
  const b = $("#want-page"), n = INFO.local ? toWant().length : 0;
  b.classList.toggle("oculto", n < 2); b.textContent = t("btn.want_page", {n: miles(n)});
}
$("#want-page").onclick = async e => {
  const b = e.currentTarget, md5s = toWant(); if (!md5s.length) return;
  b.disabled = true; b.innerHTML = `<span class="girando" aria-hidden="true"></span>${b.textContent}`;
  try { await wantAll(md5s, Object.fromEntries(ultimaBusqueda.resultados.map(l => [l.md5, titleOf(l)]))); avisoIr(tn("res.wanted", md5s.length), t("p.descargas"), "#download"); }
  catch (err) { aviso(err.message); }
  b.disabled = false; repintarBotones();
};
// cada faceta enseña las primeras y un «Ver todas» (sin cortar en silencio); una marcada más abajo la deja abierta
const FACETA_LIM = 8, FACETAS_ABIERTAS = new Set();
/** "Only in the marked ones" needs at least one mark. */
function syncOnly() {
  const only = $("#facetas input[data-k=only]"); if (!only) return;
  only.disabled = !document.querySelector("#facetas input[data-k=coleccion]:checked");
  if (only.disabled) only.checked = false;
}
function pintarFacetas(r) {
  const marcados = new Set([...document.querySelectorAll("aside input:checked")].map(x => x.dataset.k + ":" + x.value));
  const etiqueta = (k, v) => k === "tipo" ? nombreTipo(v) : k === "idioma" ? nombreIdioma(v) : k === "coleccion" ? collectionName(v) : (v || "?").toUpperCase();
  $("#facetas").innerHTML = ["tipo", "formato", "idioma", "coleccion"].map(k => {
    const vals = (r.facetas || {})[k] || [];
    const abierta = FACETAS_ABIERTAS.has(k) || vals.slice(FACETA_LIM).some(([v]) => marcados.has(k + ":" + v));
    const mas = vals.length > FACETA_LIM ? `<button type="button" class="enlace faceta-mas" data-faceta-mas="${k}">${esc(abierta ? t("kit.menos") : t("kit.todos", {n: miles(vals.length), c: ""}).trim())}</button>` : "";
    return !vals.length ? "" : `<h4>${esc(t("faceta." + k))}</h4>` + vals.slice(0, abierta ? vals.length : FACETA_LIM).map(([v, n]) =>
      `<label><input type="checkbox" data-k="${k}" value="${esc(v)}" ${marcados.has(k + ":" + v) ? "checked" : ""}>
       ${k === "tipo" ? icoTipo(v) : ""}<span>${esc(etiqueta(k, v))}</span><span class="n num">${miles(n)}</span></label>`).join("") + mas +
      (k === "coleccion" ? `<label class="faceta-only" title="${esc(t("faceta.only.tt"))}"><input type="checkbox" data-k="only" value="1" ${marcados.has("only:1") ? "checked" : ""}><span>${esc(t("faceta.only"))}</span></label>` : "");
  }).join("");
  syncOnly();
}
$("#facetas").addEventListener("click", e => {
  const b = e.target.closest("[data-faceta-mas]"); if (!b || !ultimaBusqueda) return;
  const k = b.dataset.facetaMas; FACETAS_ABIERTAS.has(k) ? FACETAS_ABIERTAS.delete(k) : FACETAS_ABIERTAS.add(k);
  pintarFacetas(ultimaBusqueda); const otro = $(`[data-faceta-mas="${k}"]`); if (otro) otro.focus();
});

/* portadas: como AA, si no hay imagen se pinta una tapa de color con título y autor */
const PORTADA_BLOQUEADA = /\/\/(babel\.hathitrust\.org|images\.isbndb\.com)\//;
function fuentesPortada(l) {
  const f = [];
  if (l._local) return [l._local, ...fuentesPortada({...l, _local: ""})];  // primero la que trae el propio archivo
  // después, la caché central de portadas del servidor (ya busca en todos los sitios por nosotros)
  if (INFO.local && INFO.portadas && /^[0-9a-f]{32}$/.test(l.md5 || "")) return ["/api/cover/" + l.md5];
  if (l.portada && !PORTADA_BLOQUEADA.test(l.portada)) f.push(l.portada);
  const isbn = (l.isbn || (l.isbn13 || "").split(",")[0] || "").trim();
  if (isbn) f.push(`https://covers.openlibrary.org/b/isbn/${encodeURIComponent(isbn)}-M.jpg?default=false`);
  return INFO.local ? f.map(x => x.startsWith("/") ? x : "/api/cover-proxy?u=" + encodeURIComponent(x)) : f;
}
function siguientePortada(img) {
  const resto = JSON.parse(img.dataset.resto || "[]");
  if (resto.length) { img.dataset.resto = JSON.stringify(resto.slice(1)); img.src = resto[0]; }
  else img.remove();
}
/* tapa de mentira para libros sin portada: tela de un color sobrio (siempre el mismo para el mismo libro) */
const TELAS = ["#264653", "#2a6f97", "#3d405b", "#6d597a", "#7f5539", "#9c4a3c", "#386641", "#5e548e", "#8a5a44", "#1d3557", "#7a4b5f", "#4a5759"];
function colorTapa(l) {
  let h = 0; for (const c of (l.md5 || l.titulo || "x")) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return TELAS[h % TELAS.length];
}
function tapa(l, enlace) {
  const f = fuentesPortada(l);
  const img = f.length ? `<img loading="lazy" decoding="async" referrerpolicy="no-referrer" src="${esc(f[0])}" alt="" data-resto="${esc(JSON.stringify(f.slice(1)))}" onerror="siguientePortada(this)">` : "";
  const falsa = `<div class="falsa" style="background:${colorTapa(l)}"><b>${esc(l.titulo || (l.extension || "").toUpperCase())}</b><i>${esc(l.autor || "")}</i></div>`;
  return enlace ? `<a class="tapa" href="${enlace}">${falsa}${img}</a>` : `<div class="tapa">${falsa}${img}</div>`;
}
/* texto de los botones Quiero / No: el icono va aquí, no en TXT */
const etiquetaLista = (lista, on) => lista === "quiero"
  ? (on ? ico("check") + esc(t("btn.quiero.on")) : esc(t("btn.quiero")))
  : (on ? ico("x") + esc(t("btn.no.on")) : esc(t("btn.no")));
const titleOf = l => `${l.titulo || ""} — ${l.autor || ""}`.slice(0, 120);
function botones(l) {
  if (!INFO.local || !l.md5) return "";  // sin md5 válido no se puede marcar
  const q = LISTAS.quiero[l.md5] !== undefined, n = LISTAS.no_quiero[l.md5] !== undefined;
  const desc = esc(JSON.stringify(titleOf(l)));
  return `<div class="acc">
    <button class="btn chico ${q ? "si" : ""}" data-lista="quiero" data-md5="${esc(l.md5)}" data-desc="${desc}">${etiquetaLista("quiero", q)}</button>
    <button class="btn chico ${n ? "no" : ""}" data-lista="no_quiero" data-md5="${esc(l.md5)}" data-desc="${desc}">${etiquetaLista("no_quiero", n)}</button>
    ${l.autor ? `<div class="menu"><button class="btn chico" data-menu>${esc(t("btn.autor"))}${ico("sdown")}</button><div class="lista oculto">
      <button data-regla="incluir" data-autor="${esc(l.autor)}">${esc(t("btn.todo_autor"))}</button>
      <button data-regla="excluir" data-autor="${esc(l.autor)}">${esc(t("btn.nada_autor"))}</button></div></div>` : ""}
  </div>`;
}
/** How many people share the book: red if it could disappear, amber if there are few. */
function sharedBy(l) {
  if (l.seeders == null) return "";
  const color = {critico: " rojo", riesgo: " ambar"}[ayudaDe(l.seeders)] || "";
  return ` <span class="chip${color}" title="${esc(tn("res.seeders", l.seeders))}">${ico("peers")} ${miles(l.seeders)}</span>`;
}
function chips(l) {
  if (!l.en_torrent) return " " + estado("mal", t("chip.no_torrent"));
  if (l.solo_contenedor) return ` <span title="${esc(t("tip.paquete"))}">${estado("ojo", t("chip.paquete"))}</span>`;
  return "";
}
function filaAbajo(l) {
  const idiomas = (l.idiomas || "").split(",").filter(Boolean).slice(0, 3).map(nombreIdioma);
  const fuentes = (l.colecciones || "").split(",").filter(Boolean).slice(0, 4).map(collectionName).join(" / ");
  const partes = [...idiomas, (l.extension || "").toUpperCase(), l.tamano ? humano(l.tamano) : "", l.anio].filter(Boolean).map(esc);
  const otros = [icoTipo(l.tipo) + " " + esc(nombreTipo(l.tipo)), fuentes ? ico("layers") + " " + esc(fuentes) : ""].filter(Boolean);
  return `<span class="fmt">${partes.join(" · ")}</span> <span class="otros">${otros.join(" · ")}</span>`;
}
// Las rutas completas son feas: se enseña solo lo útil y la ruta entera queda en el title.
function partesRuta(r) { return String(r || "").split(/[\\/]+/).filter(Boolean); }
function nombreArchivo(r) { const p = partesRuta(r); return p[p.length - 1] || ""; }
function rutaCorta(r) {
  const p = partesRuta(r); if (!p.length) return "";
  const carpetas = p.slice(-3, -1).map(esc).join('<span class="sep">›</span>');
  return `${ico("folder")} ${carpetas ? carpetas + '<span class="sep">›</span>' : ""}${esc(p[p.length - 1])}`;
}
function rutaOriginal(l) { return l.nombre_original ? `<div class="ruta" title="${esc(l.nombre_original)}">${ico("file")} ${esc(nombreArchivo(l.nombre_original))}</div>` : ""; }
function filaResultado(l) {
  return `<div class="res">${tapa(l, l.md5 ? "#book/" + l.md5 : "")}<div class="cuerpo"><div>
    ${l.md5 ? `<a class="tit" href="#book/${esc(l.md5)}">${esc(l.titulo || t("sin_titulo"))}</a>` : `<span class="tit">${esc(l.titulo || t("sin_titulo"))}</span>`}
    ${l.autor ? `<div class="linea aut" data-buscar-autor="${esc(l.autor)}">${ico("user")} ${esc(l.autor)}</div>` : ""}
    ${l.editorial || l.edicion ? `<div class="linea">${ico("building")} ${esc([l.editorial, l.edicion].filter(Boolean).join(", "))}</div>` : ""}
    ${rutaOriginal(l)}
    </div>${l.descripcion ? `<div class="desc">${esc(l.descripcion)}</div>` : ""}
    <div class="abajo">${filaAbajo(l)}${sharedBy(l)}${chips(l)}<span class="comu-ins" data-md5="${esc(l.md5 || "")}"></span></div>
  </div>${botones(l)}</div>`;
}
/* verificado / reportes / comentarios de la comunidad, en las listas de resultados */
async function insigniasComunidad() {
  const els = [...document.querySelectorAll(".comu-ins[data-md5]:empty")].filter(e => /^[0-9a-f]{32}$/.test(e.dataset.md5));
  if (!els.length) return;
  let d; try { d = await api("/api/c/summaries", {md5s: [...new Set(els.map(e => e.dataset.md5))]}); } catch (_) { return; }
  for (const e of els) {
    const x = d[e.dataset.md5]; if (!x) continue;
    const rep = Object.entries(x.reportes || {}), malo = rep.some(([k]) => k === "malware" || k === "broken" || k === "wrong_book");
    e.innerHTML = (x.verificados ? `<span class="chip verde" title="${esc(t("com.verificado", {n: x.verificados}))}">${ico("check")} ${x.verificados}</span>` : "") +
      (rep.length ? `<span class="chip ${malo ? "rojo" : "ambar"}" title="${esc(rep.map(([k, n]) => t("com.rep." + k) + " · " + n).join(", "))}">${ico("alert")} ${rep.reduce((a, [, n]) => a + n, 0)}</span>` : "") +
      (x.comentarios ? `<span class="chip" title="${esc(t("com.titulo"))}">${ico("chat")} ${x.comentarios}</span>` : "");
  }
}
/* vista de tabla: ordena la página que se ve (el orden del servidor es el selector «Ordenar») */
function tablaResultados(ls) {
  $("#resultados").innerHTML = `<div id="t-res"></div>`;
  const mini = l => { const f = fuentesPortada(l);
    return `<div class="mini" style="background:${colorTapa(l)}">${f.length ? `<img loading="lazy" referrerpolicy="no-referrer" src="${esc(f[0])}" data-resto="${esc(JSON.stringify(f.slice(1)))}" onerror="siguientePortada(this)">` : ""}</div>`; };
  const celda = x => `<span title="${esc(x)}">${esc(x)}</span>`;
  tablaOrdenable({id: "t-res", filas: ls, cols: [
    {k: "i", titulo: "", html: mini},
    {k: "t", titulo: t("tabla.titulo"), orden: l => norm(l.titulo), html: l => `<span title="${esc(l.titulo)}">${l.md5 ? `<a href="#book/${esc(l.md5)}">${esc(l.titulo || t("sin_titulo"))}</a>` : esc(l.titulo || t("sin_titulo"))}</span>${chips(l)}`},
    {k: "s", titulo: t("ficha.seeders"), num: true, orden: l => l.seeders ?? Infinity, html: sharedBy},
    {k: "a", titulo: t("tabla.autor"), orden: l => norm(l.autor), html: l => celda(l.autor || "")},
    {k: "e", titulo: t("tabla.editorial"), orden: l => norm(l.editorial), html: l => celda(l.editorial || "")},
    {k: "y", titulo: t("tabla.anio"), orden: l => +l.anio || 0, html: l => esc(l.anio || "")},
    {k: "l", titulo: t("tabla.idioma"), orden: l => norm(l.idiomas), html: l => esc(l.idiomas || "")},
    {k: "f", titulo: t("tabla.formato"), orden: l => l.extension || "", html: l => esc((l.extension || "").toUpperCase())},
    {k: "b", titulo: t("tabla.tamano"), num: true, orden: l => l.tamano || 0, html: l => l.tamano ? humanoE(l.tamano) : ""},
    {k: "k", titulo: t("tabla.tipo"), orden: l => nombreTipo(l.tipo), html: l => `${icoTipo(l.tipo)} ${esc(nombreTipo(l.tipo))}`},
    {k: "x", titulo: "", clase: "t-want", html: l => botones(l).replace('class="acc"', 'class="acc" style="flex-direction:row"')}]});
}
function limpiarFacetas() { document.querySelectorAll("aside input[type=checkbox]").forEach(x => x.checked = false); $("#n-filtros").textContent = ""; syncOnly(); }
$("#f-buscar").onsubmit = e => { e.preventDefault(); limpiarFacetas(); buscar(1); };
document.querySelectorAll("#avanzada input").forEach(i => i.addEventListener("keydown", e => { if (e.key === "Enter") { limpiarFacetas(); buscar(1); } }));
/* en el móvil los filtros van plegados tras un botón (con cuántos hay marcados) */
$("#ver-filtros").onclick = () => { const r = $(".rejilla"), on = r.classList.toggle("filtros"); $("#ver-filtros").setAttribute("aria-expanded", on); };
$("#filtros").addEventListener("change", () => { const n = document.querySelectorAll("#facetas input:checked").length; $("#n-filtros").textContent = n ? " · " + n : ""; });
$("#ver-avanzada").onclick = () => $("#avanzada").classList.toggle("oculto");
$("#orden").onchange = () => buscar(1, true);
$("#vista").onchange = () => { localStorage.setItem("vista", $("#vista").value); pintarResultados(); };
$("#facetas").onchange = () => { syncOnly(); buscar(1, true); };
$("#pestanas").onclick = e => {
  const b = e.target.closest("[data-pest]"); if (!b) return;
  PESTANA = b.dataset.pest;
  document.querySelectorAll("#pestanas button").forEach(x => x.classList.toggle("activo", x === b));
  limpiarFacetas(); buscar(1);
};
$("#paginas").onclick = e => { const b = e.target.closest("[data-pag]"); if (b) { buscar(+b.dataset.pag, true); window.scrollTo(0, 0); } };

/* The menu of a row in a table goes over the page: the frame of the table would cut it in the last rows */
function closeMenus(but) { document.querySelectorAll(".menu .lista").forEach(l => { if (l !== but) l.classList.add("oculto"); }); }
function placeMenu(button, list) {
  list.style.cssText = "";
  if (!button.closest(".t-marco") || list.classList.contains("oculto")) return;
  const r = button.getBoundingClientRect(), h = list.offsetHeight, below = r.bottom + 4;
  list.style.cssText = `position:fixed;right:auto;left:${Math.max(8, r.right - list.offsetWidth)}px;top:${below + h > innerHeight ? Math.max(8, r.top - h - 4) : below}px`;
}
addEventListener("scroll", () => closeMenus(), {passive: true, capture: true});
addEventListener("resize", () => closeMenus());
document.addEventListener("keydown", e => { if (e.key === "Escape") closeMenus(); });
/* acciones sobre libros (resultados, tabla y ficha) */
document.addEventListener("click", async e => {
  const menu = e.target.closest("[data-menu]");
  closeMenus(menu?.nextElementSibling);
  if (menu) { menu.nextElementSibling.classList.toggle("oculto"); placeMenu(menu, menu.nextElementSibling); return; }
  const ba = e.target.closest("[data-buscar-autor]");
  if (ba) { location.hash = "#search"; $("#q").value = ""; $("#a-autor").value = ba.dataset.buscarAutor; $("#avanzada").classList.remove("oculto"); limpiarFacetas(); buscar(1); return; }
  const b = e.target.closest("[data-lista]");
  if (b) {
    if (e.detail > 1) return;  // the second click of a double click would undo the first
    const ya = LISTAS[b.dataset.lista][b.dataset.md5] !== undefined;
    const saved = setList(b.dataset.md5, b.dataset.lista, !ya, JSON.parse(b.dataset.desc)); repintarBotones();
    if (enDescargas()) paintD();
    let r;
    try { r = await saved; } catch (err) { repintarBotones(); return aviso(err.message); }
    if (ya) aviso(r?.rule && r.no_quiero?.[b.dataset.md5] === undefined && b.dataset.lista === "quiero" ? t("d.ok.rule") : r?.stays ? t(r.stays.whole ? "d.ok.whole" : r.stays.whole === false ? "d.ok.half" : "d.ok.file", {c: r.stays.stays}) : t("aviso.quitado"));
    else if (b.dataset.lista === "quiero") avisoIr(t("p.ok.quiero"), t("p.descargas"), "#download");
    else aviso(t("p.ok.no"));
    if (enDescargas()) refrescarD(false);
    return;
  }
  const r = e.target.closest("[data-regla]");
  if (r) {
    try {
      const kind = r.dataset.regla, rule = {autor: [r.dataset.autor]}, missing = xs => !xs[kind].some(x => JSON.stringify(x) === JSON.stringify(rule));
      const saved = await api("/api/rules");
      if (missing(saved)) await api("/api/rules", {...saved, [kind]: [...saved[kind], rule]});
      if (rulesChanged()) { REGLAS = leerReglasDelFormulario(); if (missing(REGLAS)) REGLAS[kind].push(rule); pintarReglas(); }  // also in the ones you have not saved yet
    } catch (err) { return aviso(err.message); }
    aviso(t(r.dataset.regla === "incluir" ? "aviso.regla_todo" : "aviso.regla_nada", {a: r.dataset.autor}));
  }
});
function repintarBotones() {
  document.querySelectorAll("[data-lista]").forEach(b => {
    const on = LISTAS[b.dataset.lista][b.dataset.md5] !== undefined;
    b.classList.toggle(b.dataset.lista === "quiero" ? "si" : "no", on);
    b.innerHTML = "adop" in b.dataset && !on ? esc(t("d.adop.boton")) : etiquetaLista(b.dataset.lista, on);
  });
  paintWantPage();
}

/* toast con un enlace («Añadido. Aún no empezado · Descargas»); aviso() es solo texto */
function avisoIr(texto, enlace, href) {
  const e = $("#toast"); e.innerHTML = `${esc(texto)} · <a href="${esc(href)}">${esc(enlace)}</a>`;
  e.classList.add("ver", "con-enlace"); clearTimeout(e._t); e._t = setTimeout(() => e.classList.remove("ver", "con-enlace"), 5000);
}

