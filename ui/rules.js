/* ================================================================ reglas */
const CONDS = {
  tipo: "ficcion, no_ficcion, libro, comic, revista, norma, partitura, articulo, audiolibro, otro",
  idioma: "es, en, fr…", formato: "epub, pdf, mobi…", autor: "Asimov, Le Guin", titulo: "", serie: "Discworld",
  editorial: "", texto: "fundacion imperio", isbn: "978…", coleccion: "lgli, lgrs, zlib, upload, ia…", torrent: "libgen_li_comics",
  anio_min: "", anio_max: "", tamano_min_mb: "", tamano_max_mb: "", md5: "",
};
const NUMERICAS = new Set(["anio_min","anio_max","tamano_min_mb","tamano_max_mb"]);
async function cargarReglas() { REGLAS = await api("/api/rules"); pintarReglas(); }
function pintarReglas() {
  for (const sec of ["incluir","excluir","siempre"]) {
    $("#r-" + sec).innerHTML = (REGLAS[sec] || []).map((r, i) => `<div class="regla" data-sec="${sec}" data-i="${i}">
      ${Object.entries(r).map(([k, v]) => `<div class="cond">
        <select data-campo>${Object.keys(CONDS).map(ck => `<option value="${ck}" ${ck === k ? "selected" : ""}>${esc(t("c." + ck))}</option>`).join("")}</select>
        <input type="text" data-valor value="${esc(Array.isArray(v) ? v.join(", ") : v)}" placeholder="${esc(CONDS[k] ?? "")}">
        <button class="x" data-quitar-cond title="${esc(t("reglas.quitar_cond"))}">×</button></div>`).join("")}
      <button class="btn chico" data-mas-cond>${esc(t("reglas.mas"))}</button> <button class="btn chico" data-quitar-regla>${esc(t("reglas.borrar"))}</button></div>`).join("")
      || `<p class="gris peq">${esc(t("reglas.ninguna"))}</p>`;
  }
}
function leerReglasDelFormulario() {
  const out = {incluir:[], excluir:[], siempre:[]};
  document.querySelectorAll("#p-reglas .regla").forEach(div => {
    const r = {};
    div.querySelectorAll(".cond").forEach(c => {
      const k = c.querySelector("[data-campo]").value, v = c.querySelector("[data-valor]").value.trim();
      r[k] = !v ? "" : NUMERICAS.has(k) ? +v : v.split(",").map(x => x.trim()).filter(Boolean);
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
  else if (e.target.closest("[data-quitar-cond]")) delete r[e.target.closest(".cond").querySelector("[data-campo]").value];
  else return;
  pintarReglas();
});
$("#p-reglas").addEventListener("change", e => { if (e.target.matches("[data-campo]")) e.target.nextElementSibling.placeholder = CONDS[e.target.value] ?? ""; });
$("#guardar-reglas").onclick = async () => {
  try {
    const r = leerReglasDelFormulario();
    for (const s in r) r[s] = r[s].map(x => Object.fromEntries(Object.entries(x).filter(([, v]) => v !== "" && !(Array.isArray(v) && !v.length)))).filter(x => Object.keys(x).length);
    REGLAS = await api("/api/rules", r); pintarReglas(); $("#reglas-msg").textContent = t("reglas.guardadas"); aviso(t("reglas.guardadas"));
  } catch (e) { $("#reglas-msg").textContent = e.message; }
};

