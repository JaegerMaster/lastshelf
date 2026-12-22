/* ================================================================ búsqueda */
const PESTANAS = {
  todo: [], articulos: ["journal_article"], comics: ["book_comic", "magazine"],
  libros: ["book_nonfiction", "book_fiction", "book_unknown", "audiobook"],
};
function pintarInicio() {
  if (INFO.servidor_ok === false) return;
  const ejemplos = ["Asimov", "Cervantes", "historia", "python"];
  $("#resultados").innerHTML = `<div class="portada-inicio"><b>${esc(t("buscar.inicio.t", {n: miles(INFO.registros)}))}</b>${esc(t("buscar.inicio"))}
    <ol class="inicio-pasos"><li><i>1</i>${esc(t("inicio.p1"))}</li><li><i>2</i>${esc(t("inicio.p2"))}</li><li><i>3</i>${esc(t("inicio.p3"))}</li></ol>
    <div class="ejemplos"><span>${esc(t("inicio.ejemplos"))}</span>${ejemplos.map(x => `<button type="button" data-ejemplo="${esc(x)}">${esc(x)}</button>`).join("")}</div></div>`;
}
$("#resultados").addEventListener("click", e => {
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
  for (const k of ["tipo","idioma","formato"]) {
    let sel = [...document.querySelectorAll(`aside input[data-k=${k}]:checked`)].map(x => x.value);
    if (k === "tipo" && !sel.length) sel = PESTANAS[PESTANA];
    if (sel.length) p.set(k, sel.join(","));
  }
  p.set("orden", $("#orden").value);
  p.set("pagina", pagina || 1);
  return p;
}
async function buscar(pagina, mantenerFacetas) {
  const p = parametros(pagina);
  if (![...p.keys()].some(k => !["orden","pagina","tipo"].includes(k))) return;
  $("#resultados").innerHTML = cargandoHtml("buscar.buscando");
  try {
    const r = await api("/api/search?" + p);
    ultimaBusqueda = r;
    if (!mantenerFacetas) pintarFacetas(r);
    pintarResultados();
  } catch (e) { $("#resultados").innerHTML = `<div class="vacio">${esc(e.message)}</div>`; }
}
function pintarResultados() {
  const r = ultimaBusqueda; if (!r) return;
  $("#cuenta").textContent = r.total ? t("buscar.cuenta", {n: miles(r.total) + (r.tope ? "+" : ""), ms: r.ms}) : "";
  if (!r.resultados.length) $("#resultados").innerHTML = vacioHtml("🔍", esc(t("buscar.sin")));
  else if ($("#vista").value === "tabla") $("#resultados").innerHTML = tablaResultados(r.resultados);
  else $("#resultados").innerHTML = r.resultados.map(filaResultado).join("");
  insigniasComunidad();
  const np = Math.ceil(r.total / r.por_pagina);
  $("#paginas").innerHTML = np > 1 ? Array.from({length: Math.min(np, 40)}, (_, i) =>
    `<button class="btn chico ${i + 1 === r.pagina ? "pri" : ""}" data-pag="${i + 1}">${i + 1}</button>`).join("") : "";
}
function pintarFacetas(r) {
  const marcados = new Set([...document.querySelectorAll("aside input:checked")].map(x => x.dataset.k + ":" + x.value));
  const etiqueta = (k, v) => k === "tipo" ? nombreTipo(v) : k === "idioma" ? nombreIdioma(v) : (v || "?").toUpperCase();
  $("#facetas").innerHTML = ["tipo", "formato", "idioma"].map(k => {
    const vals = (r.facetas || {})[k] || [];
    return !vals.length ? "" : `<h4>${esc(t("faceta." + k))}</h4>` + vals.slice(0, 14).map(([v, n]) =>
      `<label><input type="checkbox" data-k="${k}" value="${esc(v)}" ${marcados.has(k + ":" + v) ? "checked" : ""}>
       <span>${esc(etiqueta(k, v))}</span><span class="n">${miles(n)}</span></label>`).join("");
  }).join("");
}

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
function colorTapa(l) {
  let h = 0; for (const c of (l.md5 || l.titulo || "x")) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return `hsl(${h % 360}deg 43% 80%)`;
}
function tapa(l, enlace) {
  const f = fuentesPortada(l);
  const img = f.length ? `<img loading="lazy" decoding="async" referrerpolicy="no-referrer" src="${esc(f[0])}" alt="" data-resto="${esc(JSON.stringify(f.slice(1)))}" onerror="siguientePortada(this)">` : "";
  const falsa = `<div class="falsa" style="background:${colorTapa(l)}"><b>${esc(l.titulo || (l.extension || "").toUpperCase())}</b><i>${esc(l.autor || "")}</i></div>`;
  return enlace ? `<a class="tapa" href="${enlace}">${falsa}${img}</a>` : `<div class="tapa">${falsa}${img}</div>`;
}
function botones(l) {
  if (!INFO.local) return "";
  const q = LISTAS.quiero[l.md5] !== undefined, n = LISTAS.no_quiero[l.md5] !== undefined;
  const desc = esc(JSON.stringify(`${l.titulo || ""} — ${l.autor || ""}`.slice(0, 120)));
  return `<div class="acc">
    <button class="btn chico ${q ? "si" : ""}" data-lista="quiero" data-md5="${l.md5}" data-desc="${desc}">${esc(t(q ? "btn.quiero.on" : "btn.quiero"))}</button>
    <button class="btn chico ${n ? "no" : ""}" data-lista="no_quiero" data-md5="${l.md5}" data-desc="${desc}">${esc(t(n ? "btn.no.on" : "btn.no"))}</button>
    ${l.autor ? `<div class="menu"><button class="btn chico" data-menu>${esc(t("btn.autor"))}</button><div class="lista oculto">
      <button data-regla="incluir" data-autor="${esc(l.autor)}">${esc(t("btn.todo_autor"))}</button>
      <button data-regla="excluir" data-autor="${esc(l.autor)}">${esc(t("btn.nada_autor"))}</button></div></div>` : ""}
  </div>`;
}
function chips(l) {
  if (!l.en_torrent) return `<span class="chip rojo">${esc(t("chip.no_torrent"))}</span>`;
  if (l.solo_contenedor) return `<span class="chip ambar" title="${esc(t("tip.paquete"))}">${esc(t("chip.paquete"))}</span>`;
  return "";
}
function filaAbajo(l) {
  const idiomas = (l.idiomas || "").split(",").filter(Boolean).slice(0, 3).map(nombreIdioma);
  const fuentes = (l.colecciones || "").split(",").filter(Boolean).slice(0, 4).join("/");
  return [...idiomas, (l.extension || "").toUpperCase(), l.tamano ? humano(l.tamano) : "", l.anio, nombreTipo(l.tipo), fuentes ? "🚀/" + fuentes : ""]
    .filter(Boolean).map(esc).join(" · ");
}
// Las rutas completas son feas: se enseña solo lo útil y la ruta entera queda en el title.
function partesRuta(r) { return String(r || "").split(/[\\/]+/).filter(Boolean); }
function nombreArchivo(r) { const p = partesRuta(r); return p[p.length - 1] || ""; }
function rutaCorta(r) {
  const p = partesRuta(r); if (!p.length) return "";
  const carpetas = p.slice(-3, -1).map(esc).join('<span class="sep">›</span>');
  return `📁 ${carpetas ? carpetas + '<span class="sep">›</span>' : ""}${esc(p[p.length - 1])}`;
}
function rutaOriginal(l) { return l.nombre_original ? `<div class="ruta" title="${esc(l.nombre_original)}">📄 ${esc(nombreArchivo(l.nombre_original))}</div>` : ""; }
function filaResultado(l) {
  return `<div class="res">${tapa(l, "#book/" + l.md5)}<div class="cuerpo"><div>
    ${rutaOriginal(l)}
    <a class="tit" href="#book/${l.md5}">${esc(l.titulo || t("sin_titulo"))}</a>
    ${l.autor ? `<div class="linea aut" data-buscar-autor="${esc(l.autor)}">👤 ${esc(l.autor)}</div>` : ""}
    ${l.editorial || l.edicion ? `<div class="linea">🏢 ${esc([l.editorial, l.edicion].filter(Boolean).join(", "))}</div>` : ""}
    </div>${l.descripcion ? `<div class="desc">${esc(l.descripcion)}</div>` : ""}
    <div class="abajo">${filaAbajo(l)}${chips(l)}<span class="comu-ins" data-md5="${esc(l.md5 || "")}"></span></div>
  </div>${botones(l)}</div>`;
}
/* ✔ verificado / ⚠ reportes / 💬 comentarios de la comunidad, en las listas de resultados */
async function insigniasComunidad() {
  const els = [...document.querySelectorAll(".comu-ins[data-md5]:empty")].filter(e => /^[0-9a-f]{32}$/.test(e.dataset.md5));
  if (!els.length) return;
  let d; try { d = await api("/api/c/summaries", {md5s: [...new Set(els.map(e => e.dataset.md5))]}); } catch (_) { return; }
  for (const e of els) {
    const x = d[e.dataset.md5]; if (!x) continue;
    const rep = Object.entries(x.reportes || {}), malo = rep.some(([k]) => k === "malware" || k === "broken" || k === "wrong_book");
    e.innerHTML = (x.verificados ? `<span class="chip verde" title="${esc(t("com.verificado", {n: x.verificados}))}">✔ ${x.verificados}</span>` : "") +
      (rep.length ? `<span class="chip ${malo ? "rojo" : "ambar"}" title="${esc(rep.map(([k, n]) => t("com.rep." + k) + " · " + n).join(", "))}">⚠ ${rep.reduce((a, [, n]) => a + n, 0)}</span>` : "") +
      (x.comentarios ? `<span class="chip" title="${esc(t("com.titulo"))}">💬 ${x.comentarios}</span>` : "");
  }
}
function tablaResultados(ls) {
  return `<table class="rayas tabla-res"><thead><tr><th></th><th>${t("tabla.titulo")}</th><th>${t("tabla.autor")}</th><th>${t("tabla.editorial")}</th>
    <th>${t("tabla.anio")}</th><th>${t("tabla.idioma")}</th><th>${t("tabla.formato")}</th><th class="num">${t("tabla.tamano")}</th><th>${t("tabla.tipo")}</th><th></th></tr></thead><tbody>
    ${ls.map(l => {
      const f = fuentesPortada(l);
      return `<tr><td><div class="mini" style="background:${colorTapa(l)}">${f.length ? `<img loading="lazy" referrerpolicy="no-referrer" src="${esc(f[0])}" data-resto="${esc(JSON.stringify(f.slice(1)))}" onerror="siguientePortada(this)">` : ""}</div></td>
      <td title="${esc(l.titulo)}"><a href="#book/${l.md5}">${esc(l.titulo || t("sin_titulo"))}</a>${chips(l)}</td><td title="${esc(l.autor)}">${esc(l.autor)}</td>
      <td title="${esc(l.editorial)}">${esc(l.editorial)}</td><td>${esc(l.anio)}</td><td>${esc(l.idiomas)}</td><td>${esc((l.extension || "").toUpperCase())}</td>
      <td class="num">${l.tamano ? humano(l.tamano) : ""}</td><td>${esc(nombreTipo(l.tipo))}</td><td>${botones(l).replace('class="acc"', 'class="acc" style="flex-direction:row"')}</td></tr>`;
    }).join("")}</tbody></table>`;
}
function limpiarFacetas() { document.querySelectorAll("aside input[type=checkbox]").forEach(x => x.checked = false); }
$("#f-buscar").onsubmit = e => { e.preventDefault(); limpiarFacetas(); buscar(1); };
document.querySelectorAll("#avanzada input").forEach(i => i.addEventListener("keydown", e => { if (e.key === "Enter") { limpiarFacetas(); buscar(1); } }));
$("#ver-avanzada").onclick = () => $("#avanzada").classList.toggle("oculto");
$("#orden").onchange = () => buscar(1, true);
$("#vista").onchange = () => { localStorage.setItem("vista", $("#vista").value); pintarResultados(); };
$("#facetas").onchange = () => buscar(1, true);
$("#pestanas").onclick = e => {
  const b = e.target.closest("[data-pest]"); if (!b) return;
  PESTANA = b.dataset.pest;
  document.querySelectorAll("#pestanas button").forEach(x => x.classList.toggle("activo", x === b));
  limpiarFacetas(); buscar(1);
};
$("#paginas").onclick = e => { const b = e.target.closest("[data-pag]"); if (b) { buscar(+b.dataset.pag, true); window.scrollTo(0, 0); } };

/* acciones sobre libros (resultados, tabla y ficha) */
document.addEventListener("click", async e => {
  const menu = e.target.closest("[data-menu]");
  document.querySelectorAll(".menu .lista").forEach(l => { if (!menu || l !== menu.nextElementSibling) l.classList.add("oculto"); });
  if (menu) { menu.nextElementSibling.classList.toggle("oculto"); return; }
  const ba = e.target.closest("[data-buscar-autor]");
  if (ba) { location.hash = "#search"; $("#q").value = ""; $("#a-autor").value = ba.dataset.buscarAutor; $("#avanzada").classList.remove("oculto"); limpiarFacetas(); buscar(1); return; }
  const b = e.target.closest("[data-lista]");
  if (b && !b.closest("#p-listas")) {
    const ya = LISTAS[b.dataset.lista][b.dataset.md5] !== undefined;
    try { LISTAS = await api("/api/lists", {md5: b.dataset.md5, lista: b.dataset.lista, accion: ya ? "quitar" : "poner", desc: JSON.parse(b.dataset.desc)}); }
    catch (err) { return aviso(err.message); }
    repintarBotones(); aviso(t(ya ? "aviso.quitado" : (b.dataset.lista === "quiero" ? "aviso.quiero" : "aviso.no")));
    return;
  }
  const r = e.target.closest("[data-regla]");
  if (r) {
    REGLAS = await api("/api/rules");
    REGLAS[r.dataset.regla].push({autor: [r.dataset.autor]});
    await api("/api/rules", REGLAS);
    aviso(t(r.dataset.regla === "incluir" ? "aviso.regla_todo" : "aviso.regla_nada", {a: r.dataset.autor}));
  }
});
function repintarBotones() {
  document.querySelectorAll("[data-lista]").forEach(b => {
    if (b.closest("#p-listas")) return;
    const on = LISTAS[b.dataset.lista][b.dataset.md5] !== undefined;
    b.classList.toggle(b.dataset.lista === "quiero" ? "si" : "no", on);
    b.textContent = t(b.dataset.lista === "quiero" ? (on ? "btn.quiero.on" : "btn.quiero") : (on ? "btn.no.on" : "btn.no"));
  });
}

