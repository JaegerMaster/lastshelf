/* ================================================================ reglas */
const CONDS = {
  tipo: "ficcion, no_ficcion, libro, comic, revista, norma, partitura, articulo, audiolibro, otro",
  idioma: "es, en, fr…", formato: "epub, pdf, mobi…", autor: "Asimov, Le Guin", titulo: "", serie: "Discworld",
  editorial: "", texto: "fundacion imperio", isbn: "978…", coleccion: "lgli, lgrs, zlib, upload, ia…", torrent: "libgen_li_comics",
  anio_min: "", anio_max: "", tamano_min_mb: "", tamano_max_mb: "", md5: "",
};
const NUMERICAS = new Set(["anio_min","anio_max","tamano_min_mb","tamano_max_mb"]);
let RULES_SAVED = null;  // the form as it was when your rules were read or saved
const rulesForm = () => JSON.stringify(leerReglasDelFormulario()), rulesChanged = () => RULES_SAVED !== null && rulesForm() !== RULES_SAVED;
async function cargarReglas() {
  const saved = rulesChanged() ? null : await api("/api/rules").catch(e => { aviso(e.message); return null; });
  if (rulesChanged()) { REGLAS = leerReglasDelFormulario(); pintarReglas(); $("#reglas-msg").textContent = t("aj.sin_guardar"); }  // you had not saved: it is still there
  else if (saved) { REGLAS = saved; pintarReglas(); RULES_SAVED = rulesForm(); $("#reglas-msg").textContent = ""; }
  cargarCoinciden();
}
function pintarReglas() {
  const nuevo = sec => `<button class="btn chico" type="button" data-add="${sec}">${esc(t("reglas.nueva"))}</button>`;
  cabsFijas($("#p-reglas"), Object.fromEntries(["incluir","excluir","siempre"].map(s => ["r-" + s, esc(tn("p.r.n", (REGLAS[s] || []).length))])),
    {"r-incluir": nuevo("incluir"), "r-excluir": nuevo("excluir"), "r-siempre": nuevo("siempre")});
  pintarCoinciden();
  for (const sec of ["incluir","excluir","siempre"]) {
    $("#r-" + sec).innerHTML = (REGLAS[sec] || []).map((r, i) => `<div class="regla" data-sec="${sec}" data-i="${i}">
      ${Object.entries(r).map(([k, v]) => `<div class="cond">
        <select data-campo>${Object.keys(CONDS).map(ck => `<option value="${ck}" ${ck === k ? "selected" : ""}>${esc(t("c." + ck))}</option>`).join("")}</select>
        <input type="text" data-valor value="${esc(Array.isArray(v) ? v.join(", ") : v)}" placeholder="${esc(CONDS[k] ?? "")}">
        <button class="ib" type="button" data-quitar-cond title="${esc(t("reglas.quitar_cond"))}">${ico("x")}</button></div>`).join("")}
      <button class="btn chico" data-mas-cond>${esc(t("reglas.mas"))}</button> <button class="btn chico" data-quitar-regla>${esc(t("reglas.borrar"))}</button></div>`).join("")
      || `<p class="gris peq">${esc(t("reglas.ninguna"))}</p>`;
  }
}
const numberOf = (k, v) => (k.startsWith("anio") ? /^\d{1,4}$/ : /^\d+([.,]\d+)?$/).test(v) ? +v.replace(",", ".") : null;
/** What is written in the form. A number that is not one stays as it was written: saving will point at it. The same
    condition twice in a rule becomes one, with both values. */
function leerReglasDelFormulario() {
  const out = {incluir:[], excluir:[], siempre:[]};
  document.querySelectorAll("#p-reglas .regla").forEach(div => {
    const r = {};
    div.querySelectorAll(".cond").forEach(c => {
      const k = c.querySelector("[data-campo]").value, v = c.querySelector("[data-valor]").value.trim();
      if (NUMERICAS.has(k)) { if (v || !(k in r)) r[k] = numberOf(k, v) ?? v; return; }
      const values = v.split(",").map(x => x.trim()).filter(Boolean);
      r[k] = [...new Set([...(r[k] || []), ...values])];
    });
    out[div.dataset.sec].push(r);
  });
  return out;
}
$("#p-reglas").addEventListener("click", e => {
  const add = e.target.closest("[data-add]");
  if (add) { REGLAS = leerReglasDelFormulario(); REGLAS[add.dataset.add].push({autor: ""}); pintarReglas(); return; }
  const div = e.target.closest(".regla"); if (!div) return;
  REGLAS = leerReglasDelFormulario();
  const r = REGLAS[div.dataset.sec][+div.dataset.i] || {};
  if (e.target.closest("[data-quitar-regla]")) REGLAS[div.dataset.sec].splice(+div.dataset.i, 1);
  else if (e.target.closest("[data-mas-cond]")) { const libre = Object.keys(CONDS).find(k => !(k in r)); if (libre) r[libre] = ""; }
  else if (e.target.closest("[data-quitar-cond]")) { e.target.closest(".cond").remove(); REGLAS = leerReglasDelFormulario(); }
  else return;
  pintarReglas();
});
$("#p-reglas").addEventListener("change", e => { if (e.target.matches("[data-campo]")) e.target.nextElementSibling.placeholder = CONDS[e.target.value] ?? ""; });
$("#p-reglas").addEventListener("keydown", e => { if (e.key === "Enter" && e.target.matches("[data-valor]")) { e.preventDefault(); $("#guardar-reglas").click(); } });
/* Libros que encajan con tus reglas: los del plan (/api/plan «libros») que no están en «Quiero».
   El título sale de Mis libros si ya lo tienes; si no, solo se sabe el md5. */
let COINCIDEN = null;  // {plan, libreria: {md5: entrada de /api/library}}
async function cargarCoinciden() {
  const [plan, lib] = await Promise.all([api("/api/plan").catch(() => ({})), getLibrary().catch(() => ({libros: []}))]);
  const libreria = {};
  for (const x of lib.libros || []) { const m = (x.libro?.md5 || x.md5_calc || "").toLowerCase(); if (m) libreria[m] = x; }
  // the torrents you share whole bring all their books
  const whole = new Set((lib.whole || []).filter(x => x.progress >= 1).map(x => x.hash));
  COINCIDEN = {plan, libreria, whole}; pintarCoinciden();
}
function filasCoinciden() {
  const {plan, libreria, whole} = COINCIDEN, quiero = new Set(Object.keys(LISTAS.quiero).map(m => m.toLowerCase()));
  const no = new Set(Object.keys(LISTAS.no_quiero).map(m => m.toLowerCase()));
  if (plan.desactualizado) return [];  // made with other rules or lists: those books may no longer match
  return Object.entries(plan.libros || {}).filter(([m]) => !quiero.has(m) && !no.has(m)).map(([md5, p]) => {
    const x = libreria[md5], l = x?.libro || {};
    return {md5, p, x, have: !!x || p.estado === "listo" && whole.has(p.btih), titulo: l.titulo || (x ? x.archivo.replace(/\.[^.]+$/, "") : ""), autor: l.autor || "", bytes: p.bytes || x?.tamano || 0};
  });
}
const rangoCoincide = f => f.have ? 3 : {listo: 2, paquete: 1}[f.p.estado] ?? 0;  // sin torrent primero, lo que tienes al final
const estadoCoincide = f => f.have ? estado("ok", t("p.r.e.tengo")) : f.p.estado === "sin_torrent" ? estado("mal", t("p.r.e.sin"))
  : estado("gris", t(f.p.estado === "paquete" ? "p.r.e.paquete" : "p.r.e.listo"));
function pintarCoinciden() {
  const sec = $("#r-libros"); if (!sec || !COINCIDEN) return;
  const fs = filasCoinciden();
  ponerCab(sec, {id: "r-libros", icono: "books", titulo: t("p.r.libros"), resumen: fs.length ? esc(t("p.r.libros.res", {n: miles(fs.length)})) : ""});
  $("#r-libros-aviso").innerHTML = fs.length ? "" : aviso2("idle", t("p.r.vacio"), t("p.r.vacio.p"), `<a class="btn" href="#download">${ico("search")}${esc(t("p.r.ir"))}</a>`);
  if (!fs.length) { $("#t-r-libros").innerHTML = ""; return; }
  tablaOrdenable({id: "t-r-libros", nombre: t("p.libros"), limite: 10, clave: f => f.md5, filas: fs, porDefecto: (a, b) => rangoCoincide(a) - rangoCoincide(b),
    cols: [
      {k: "t", titulo: t("p.r.c.libro"), orden: f => norm(f.titulo || f.md5), html: f => `<a class="corta" href="#book/${esc(f.md5)}" title="${esc(f.titulo || f.md5)}">${f.titulo ? esc(f.titulo) : `<span class="mono peq">${esc(f.md5)}</span>`}</a>${f.autor ? `<div class="gris peq corta" title="${esc(f.autor)}">${esc(f.autor)}</div>` : ""}`},
      {k: "c", titulo: t("p.r.c.de"), orden: f => norm(f.p.coleccion), html: f => f.p.coleccion ? `${esc(f.p.coleccion)}<div class="mono peq gris corta" title="${esc(f.p.ruta || "")}">${esc(nombreCorto(nombreArchivo(f.p.ruta)))}</div>` : ""},
      {k: "b", titulo: t("tabla.tamano"), num: true, orden: f => f.bytes, html: f => f.bytes ? esc(humanoE(f.bytes)) : ""},
      {k: "e", titulo: t("p.c.estado"), orden: rangoCoincide, html: estadoCoincide},
      {k: "x", titulo: "", html: f => `<button class="ib" type="button" data-no-coincide="${esc(f.md5)}" title="${esc(t("p.no"))}" aria-label="${esc(t("p.no"))}">${ico("ban")}</button>`},
    ]});
}
$("#t-r-libros").addEventListener("click", async e => {
  const b = e.target.closest("[data-no-coincide]"); if (!b) return;
  const f = filasCoinciden().find(x => x.md5 === b.dataset.noCoincide); if (!f) return;
  b.disabled = true;
  try { await setList(f.md5, "no_quiero", true, [f.titulo, f.autor].filter(Boolean).join(" — ").slice(0, 120) || f.md5); }
  catch (err) { b.disabled = false; return aviso(err.message); }
  aviso(t("p.ok.no")); pintarCoinciden();
});
/** The numbers that cannot be understood, and a number that is written twice in the same rule. */
function wrongConditions() {
  return [...document.querySelectorAll("#p-reglas .regla")].flatMap(rule => {
    const seen = new Set();
    return [...rule.querySelectorAll(".cond")].map(c => {
      const k = c.querySelector("[data-campo]").value, box = c.querySelector("[data-valor]"), v = box.value.trim();
      const bad = NUMERICAS.has(k) && !!v && (numberOf(k, v) === null || seen.has(k));
      if (v) seen.add(k);
      box.classList.toggle("wrong", bad); box.setAttribute("aria-invalid", bad);
      return bad && box;
    }).filter(Boolean);
  });
}
$("#guardar-reglas").onclick = async () => {
  const wrong = wrongConditions();
  if (wrong.length) { $("#reglas-msg").textContent = t("rules.wrong"); wrong[0].focus(); return; }
  try {
    const r = leerReglasDelFormulario();
    for (const s in r) r[s] = r[s].map(x => Object.fromEntries(Object.entries(x).filter(([, v]) => v !== "" && !(Array.isArray(v) && !v.length)))).filter(x => Object.keys(x).length);
    REGLAS = await api("/api/rules", r); pintarReglas(); RULES_SAVED = rulesForm(); $("#reglas-msg").textContent = t("reglas.guardadas"); aviso(t("reglas.guardadas"));
  } catch (e) { $("#reglas-msg").textContent = e.message; }
};

