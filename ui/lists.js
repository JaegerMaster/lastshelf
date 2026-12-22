/* ================================================================ listas */
async function pintarListas() {
  LISTAS = await api("/api/lists");
  const pinta = (obj, nombre) => Object.keys(obj).length ? Object.entries(obj).map(([m, d]) =>
    `<div class="res" style="padding:7px 0"><div class="cuerpo"><a href="#book/${m}">${esc(d || m)}</a><div class="ruta">${m}</div></div>
     <button class="x" title="${esc(t("quitar"))}" data-quitar-lista="${nombre}" data-md5="${m}">×</button></div>`).join("")
     : vacioHtml(nombre === "quiero" ? "📚" : "🚫", esc(t("listas.vacia")), nombre === "quiero" ? `<a class="btn chico pri" href="#search">${esc(t("ir.buscar"))}</a>` : "");
  $("#l-quiero").innerHTML = pinta(LISTAS.quiero, "quiero");
  $("#l-no").innerHTML = pinta(LISTAS.no_quiero, "no_quiero");
  $("#n-quiero").textContent = Object.keys(LISTAS.quiero).length;
  $("#n-no").textContent = Object.keys(LISTAS.no_quiero).length;
}
$("#p-listas").addEventListener("click", async e => {
  const b = e.target.closest("[data-quitar-lista]"); if (!b) return;
  LISTAS = await api("/api/lists", {md5: b.dataset.md5, lista: b.dataset.quitarLista, accion: "quitar"});
  pintarListas();
});

