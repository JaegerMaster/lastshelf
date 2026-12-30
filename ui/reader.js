/* ================================================================ lector */
const LEC = {id: null, info: null, pos: 0, tam: +(localStorage.getItem("lec_tam") || 100)};
async function leer(id) {
  const x = porId(id); if (!x) return;
  if (!LEGIBLE.has(x.formato)) return abrirFuera(id, false);
  let info;
  try { info = await api("/api/reader/" + id); } catch (e) { return aviso(e.message); }
  if (info.tipo === "otro") return abrirFuera(id, false);
  Object.assign(LEC, {id, info, pos: +(localStorage.getItem("lec_pos_" + id) || 0)});
  $("#lec-guardar").href = "/save/" + encodeURIComponent(id);
  $("#lec-titulo").textContent = x.libro?.titulo || x.archivo;
  $("#lector").classList.remove("oculto"); document.body.style.overflow = "hidden";
  LEC.from = window.navigation?.currentEntry?.key;
  history.pushState({reader: LEC.step = Date.now()}, "");  // "Back" closes the book
  LEC.steps = history.length;
  pintarLector();
}
function pintarLector() {
  // a new frame for each page: the pages of a frame that stays would be steps of "Back"
  const old = $("#lec-marco"), marco = old.cloneNode(); marco.removeAttribute("src");
  const {info, id} = LEC, img = $("#lec-img");
  const n = info.tipo === "epub" ? info.capitulos.length : info.tipo === "cbz" ? info.paginas.length : 1;
  LEC.pos = Math.max(0, Math.min(LEC.pos, n - 1));
  localStorage.setItem("lec_pos_" + id, LEC.pos);
  const pag = n > 1;
  ["#lec-ant", "#lec-sig", "#lec-pos"].forEach(s => $(s).classList.toggle("oculto", !pag));
  $(".lec-tam").classList.toggle("oculto", info.tipo !== "epub");
  $("#lec-pos").textContent = ` ${LEC.pos + 1} / ${n} `;
  const oscuro = document.documentElement.dataset.tema === "oscuro" ? 1 : 0;
  const parte = p => "/read/" + id + "/" + p.split("/").map(encodeURIComponent).join("/");
  if (info.tipo === "cbz" || info.tipo === "imagen") {
    marco.classList.add("oculto"); img.classList.remove("oculto"); img.src = info.tipo === "imagen" ? "/file/" + id : parte(info.paginas[LEC.pos]);
  } else {
    img.classList.add("oculto"); marco.classList.remove("oculto");
    // EPUB/TXT aislados (sin scripts); el visor de PDF del navegador no funciona aislado.
    if (info.tipo === "pdf") marco.removeAttribute("sandbox"); else marco.setAttribute("sandbox", "");
    marco.src = info.tipo === "epub" ? parte(info.capitulos[LEC.pos]) + `?t=${LEC.tam}&o=${oscuro}` : "/file/" + id;
  }
  old.replaceWith(marco);
}
function hideReader() {
  const old = $("#lec-marco"), empty = old.cloneNode(); empty.removeAttribute("src"); old.replaceWith(empty);
  $("#lector").classList.add("oculto"); document.body.style.overflow = "";
}
const readerOpen = () => !$("#lector").classList.contains("oculto");
// The links inside a book are steps of the history too, and going back one by one would need as many presses: the book closes
// at once, and then the history goes to where it was opened, whatever steps there are. A browser that cannot do that
// forgets that this step was of the reader: "Back" goes on from there
function cerrarLector() {
  const forget = () => history.replaceState(null, "");
  hideReader();
  if (history.state?.reader !== LEC.step) return;
  if (LEC.from) navigation.traverseTo(LEC.from).committed.catch(forget);
  else if (history.length === LEC.steps) history.back();
  else forget();
}
addEventListener("popstate", () => { if (readerOpen() && history.state?.reader !== LEC.step) hideReader(); });
$("#lec-cerrar").onclick = cerrarLector;
$("#lec-ant").onclick = () => { LEC.pos--; pintarLector(); };
$("#lec-sig").onclick = () => { LEC.pos++; pintarLector(); };
$("#lec-menos").onclick = () => { LEC.tam = Math.max(60, LEC.tam - 10); localStorage.setItem("lec_tam", LEC.tam); pintarLector(); };
$("#lec-mas").onclick = () => { LEC.tam = Math.min(220, LEC.tam + 10); localStorage.setItem("lec_tam", LEC.tam); pintarLector(); };
$("#lec-externo").onclick = () => abrirFuera(LEC.id, false);
$("#lec-carpeta").onclick = () => abrirFuera(LEC.id, true);
document.addEventListener("keydown", e => {
  if (!readerOpen()) return;
  if (e.key === "Escape") cerrarLector();
  if (e.key === "ArrowRight" && LEC.info && LEC.info.tipo !== "pdf") { LEC.pos++; pintarLector(); }
  if (e.key === "ArrowLeft" && LEC.info && LEC.info.tipo !== "pdf") { LEC.pos--; pintarLector(); }
});
