/* ================================================================ ficha */
// una sección de la ficha: cabecera del kit y su contenido (HTML ya escapado)
const secFicha = (id, icono, titulo, html, resumen) => `<section class="sec" data-sec="${id}">${cabSeccion({id, icono, titulo, resumen})}${html}</section>`;
const seedersOf = x => `${etiquetaAyuda(x.seeders)}<span class="num">${ico("peers")} ${x.seeders ?? "?"} ${esc(t("ficha.seeders")).toLowerCase()}</span>`;
/* The number that comes with the book can be from when the catalog was made. The public map has today's: the app looks
   there for the torrents of this book, and the page changes the ones that are different. */
async function seedersToday(torrents) {
  if (!INFO.local || !torrents.length) return;
  const r = await api("/api/seeders?" + torrents.slice(0, 50).map(x => "path=" + encodeURIComponent(x.ruta)).join("&")).catch(() => null);
  if (r) for (const x of torrents) {
    const n = r.seeders[x.ruta]; if (n == null || n === x.seeders) continue;
    x.seeders = n;
    document.querySelectorAll("#ficha .torr-s").forEach(e => { if (e.dataset.path === x.ruta) e.innerHTML = seedersOf(x); });
    document.querySelectorAll("#ficha [data-sembrar]").forEach(e => { if (e.dataset.ruta === x.ruta) e.dataset.seeders = n; });
  }
}
// a book opened in its own tab has nowhere to go back to: then it goes to the search
$("#ficha").addEventListener("click", e => { if (e.target.closest("[data-back]") && ir.times > 1) { e.preventDefault(); history.back(); } });
let BOOKS_ASKED = 0;  // the same as in the search: only the last book you opened is painted
async function verLibro(md5) {
  const turn = ++BOOKS_ASKED;
  const box = $("#ficha"), again = () => verLibro(md5);
  box.innerHTML = cargandoHtml("cargando");
  const wait = patient(box, "book", again);
  try {
    const l = await call("/api/book/" + md5, undefined, wait.signal), d = l.detalles || {};
    if (turn !== BOOKS_ASKED) return;
    l.nombre_original = d.original_filename_best || "";
    if (INFO.local && /^[0-9a-f]{32}$/.test(l.md5 || "")) l._local = "/api/my-cover/" + l.md5;  // si lo tienes: la portada grande del propio archivo
    const fila = (k, v) => v && String(v).trim() ? `<dt>${esc(t(k))}</dt><dd>${v}</dd>` : "";
    // where the file came from ("Kolxo3 -- 7"), without the codes and program data that come in the same list
    const origin = (d.comments_multiple || []).filter(x => typeof x === "string" && x.length <= 160 && /\S\s+\S/.test(x) && !/^\s*[{[]|^(producers|bookmarks|creators?):/i.test(x)).slice(0, 6);
    const lista = a => (a || []).filter(Boolean).map(esc).join("<br>");
    const ids = Object.entries(d.identifiers_unified || {}).filter(([k]) => k !== "aacid" && k !== "md5")
      .map(([k, v]) => `<dt>${esc(k)}</dt><dd class="mono peq">${v.slice(0, 8).map(esc).join(", ")}${v.length > 8 ? " …" : ""}</dd>`).join("");
    const clas = Object.entries(d.classifications_unified || {}).filter(([k]) => !["torrent","collection"].includes(k))
      .map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v.slice(0, 6).map(esc).join(", ")}</dd>`).join("");
    const torr = (l.torrents || []).map(x => `<div class="torr" data-torr="${esc((x.btih || "").toLowerCase())}">
        <div class="torr-n mono"><span class="corta" title="${esc(x.ruta)}">${esc(x.ruta.split("/").pop())}</span></div>
        <div class="torr-m">${x.contenedor ? estado("ojo", t("ficha.paquete")) : ""}${x.obsoleto ? estado("mal", t("ficha.obsoleto")) : ""}<span class="torr-s" data-path="${esc(x.ruta)}">${seedersOf(x)}</span><span class="num">${ico("disk")} ${x.tamano ? humanoE(x.tamano) : "?"}</span><span title="${esc(x.ruta)}">${ico("layers")} ${esc(x.ruta.split("/").slice(0, 2).join("/"))}</span></div>
        <div class="torr-b">${INFO.local && x.magnet && !x.obsoleto ? `<button class="btn btn-donar" data-sembrar="${esc(x.btih || "")}" data-magnet="${esc(x.magnet)}" data-ruta="${esc(x.ruta)}" data-tam="${x.tamano || 0}" data-seeders="${x.seeders ?? ""}">${ico("heart")}${esc(t("sem.boton"))}</button>` : ""}</div></div>`).join("");
    $("#ficha").innerHTML = `<p><a href="#search" data-back>${esc(t("ficha.volver"))}</a></p><div class="ficha"><div>
        ${rutaOriginal(l)}
        <h1>${esc(l.titulo || t("sin_titulo"))}</h1>
        ${l.editorial || l.edicion ? `<div class="linea">${ico("building")} ${esc([l.editorial, l.edicion].filter(Boolean).join(", "))}</div>` : ""}
        ${l.autor ? `<div class="linea"><a href="javascript:void 0" data-buscar-autor="${esc(l.autor)}">${ico("user")} ${esc(l.autor)}</a></div>` : ""}
        <div class="abajo">${filaAbajo(l)} ${chips(l)}</div>
        ${botones(l).replace('class="acc"', 'class="acc" style="flex-direction:row;flex-wrap:wrap"')}
        ${d.stripped_description_best ? secFicha("f-desc", "doc", t("ficha.desc"), `<div class="textodesc">${esc(d.stripped_description_best)}</div>`) : ""}
        ${secFicha("f-datos", "list", t("ficha.datos"), `<dl class="dl">
          ${fila("ficha.otros_tit", lista((d.title_additional || []).slice(0, 6)))}${fila("ficha.otros_aut", lista((d.author_additional || []).slice(0, 6)))}
          ${fila("ficha.nombre", esc(d.original_filename_best))}${fila("ficha.anadido", esc(d.added_date_best))}
          ${fila("ficha.origin", lista(origin))}${fila("ficha.colecciones", esc((l.colecciones || "").split(",").filter(Boolean).map(collectionName).join(", ")))}${fila("md5", `<code>${esc(l.md5)}</code>`)}
          ${fila("ficha.problemas", lista((d.problems || []).map(p => p.type || JSON.stringify(p))))}
        </dl>`)}
        ${ids ? secFicha("f-ids", "key", t("ficha.ids"), `<dl class="dl">${ids}</dl>`) : ""}
        ${clas ? secFicha("f-clas", "layers", t("ficha.clas"), `<dl class="dl">${clas}</dl>`) : ""}
        ${secFicha("f-torr", "magnet", t("ficha.torrents"), torr ? `<div class="torrs">${torr}</div><p class="peq gris">${esc(t("sem.nota"))}</p>` : `<p class="gris">${esc(t("ficha.sin_t"))}</p>`,
          (l.torrents || []).length > 1 ? esc(t("p.f.torrents.res", {n: miles(l.torrents.length)})) : "")}
        <section class="sec comu" data-sec="f-com" id="comu"></section>
      </div><div>${tapa(l)}</div></div>`;
    document.querySelectorAll("#ficha .sec").forEach(aplicarPlegado);
    pintarComunidad(l.md5); marcarSembrados(); seedersToday(l.torrents || []);
  } catch (e) {
    if (turn !== BOOKS_ASKED || wait.signal.aborted) return;
    failed(box, e.message, again);
  } finally { wait.done(); }
}


/* ================================================================ books sent by the website: #get/<md5>.<md5>… */
/** Your book first, then the ones that come with it. Any website can make such a link, so nothing is added until you accept. */
function receiveBooks(arg) {
  const md5s = [...new Set((arg || "").toLowerCase().split("."))].filter(m => ES_MD5.test(m)).slice(0, 501);
  history.replaceState(null, "", md5s.length ? "#book/" + md5s[0] : "#search");  // reloading the page does not ask again
  ir();
  if (!md5s.length || !INFO.local) return;
  const v = ventana(`<h2>${esc(t(md5s.length > 1 ? "get.title" : "get.title1", {n: miles(md5s.length)}))}</h2>
    <p class="dialogo-texto">${esc(t("get.p"))}</p><ul class="get-list">${cargandoHtml("cargando")}</ul>
    <div class="modal-pie"><button class="btn" type="button" data-cerrar>${esc(t("kit.cancelar"))}</button><button class="btn pri" type="button" data-add>${esc(t("get.add"))}</button></div>`);
  const list = v.querySelector(".get-list"), add = v.querySelector("[data-add]");
  const row = (m, x = {}) => `<li><b>${esc(x.titulo || m)}</b> <span class="gris">${esc([x.autor, x.tamano ? humanoE(x.tamano) : ""].filter(Boolean).join(" · "))}</span></li>`;
  const titles = {};
  api("/api/titles", {md5s}).catch(() => ({})).then(info => { for (const m in info) titles[m] = titleOf(info[m]); list.innerHTML = md5s.map(m => row(m, info[m])).join(""); });
  add.onclick = async () => {
    add.disabled = true;
    try { await wantAll(md5s, titles); }
    catch (err) { add.disabled = false; return aviso(err.message); }
    v.cerrar(); aviso(t("p.ok.quiero")); location.hash = "#download";
  };
}
