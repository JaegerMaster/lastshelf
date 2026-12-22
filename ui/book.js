/* ================================================================ ficha */
async function verLibro(md5) {
  $("#ficha").innerHTML = cargandoHtml("cargando");
  try {
    const l = await api("/api/book/" + md5), d = l.detalles || {};
    l.nombre_original = d.original_filename_best || "";
    if (INFO.local && /^[0-9a-f]{32}$/.test(l.md5 || "")) l._local = "/api/my-cover/" + l.md5;  // si lo tienes: la portada grande del propio archivo
    const fila = (k, v) => v && String(v).trim() ? `<dt>${esc(t(k))}</dt><dd>${v}</dd>` : "";
    const lista = a => (a || []).filter(Boolean).map(esc).join("<br>");
    const ids = Object.entries(d.identifiers_unified || {}).filter(([k]) => k !== "aacid" && k !== "md5")
      .map(([k, v]) => `<dt>${esc(k)}</dt><dd class="mono peq">${v.slice(0, 8).map(esc).join(", ")}${v.length > 8 ? " …" : ""}</dd>`).join("");
    const clas = Object.entries(d.classifications_unified || {}).filter(([k]) => !["torrent","collection"].includes(k))
      .map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v.slice(0, 6).map(esc).join(", ")}</dd>`).join("");
    const torr = (l.torrents || []).map(x => `<div class="torr" data-torr="${esc((x.btih || "").toLowerCase())}">
        <div class="torr-n mono">${esc(x.ruta.split("/").pop())}</div>
        <div class="torr-m">${x.contenedor ? `<span class="chip ambar">${t("ficha.paquete")}</span>` : ""}${x.obsoleto ? `<span class="chip rojo">${t("ficha.obsoleto")}</span>` : ""}${etiquetaAyuda(x.seeders)}<span>${x.seeders ?? "?"} ${esc(t("ficha.seeders")).toLowerCase()}</span><span>${x.tamano ? humano(x.tamano) : "?"}</span><span title="${esc(x.ruta)}">${esc(x.ruta.split("/").slice(0, 2).join("/"))}</span></div>
        <div class="torr-b">${INFO.local && x.magnet && !x.obsoleto ? `<button class="btn btn-donar" data-sembrar="${esc(x.btih || "")}" data-magnet="${esc(x.magnet)}" data-ruta="${esc(x.ruta)}" data-tam="${x.tamano || 0}" data-seeders="${x.seeders ?? ""}"><span aria-hidden="true">💚</span>${esc(t("sem.boton"))}</button>` : ""}</div></div>`).join("");
    $("#ficha").innerHTML = `<p><a href="javascript:history.back()">${esc(t("ficha.volver"))}</a></p><div class="ficha"><div>
        ${rutaOriginal(l)}
        <h1>${esc(l.titulo || t("sin_titulo"))}</h1>
        ${l.editorial || l.edicion ? `<div class="linea">🏢 ${esc([l.editorial, l.edicion].filter(Boolean).join(", "))}</div>` : ""}
        ${l.autor ? `<div class="linea"><a href="javascript:void 0" data-buscar-autor="${esc(l.autor)}">👤 ${esc(l.autor)}</a></div>` : ""}
        <div class="abajo">${filaAbajo(l)} ${chips(l)}</div>
        ${botones(l).replace('class="acc"', 'class="acc" style="flex-direction:row;flex-wrap:wrap"')}
        ${d.stripped_description_best ? `<h3>${esc(t("ficha.desc"))}</h3><div class="textodesc">${esc(d.stripped_description_best)}</div>` : ""}
        <h3>${esc(t("ficha.datos"))}</h3><dl class="dl">
          ${fila("ficha.otros_tit", lista((d.title_additional || []).slice(0, 6)))}${fila("ficha.otros_aut", lista((d.author_additional || []).slice(0, 6)))}
          ${fila("ficha.nombre", esc(d.original_filename_best))}${fila("ficha.anadido", esc(d.added_date_best))}
          ${fila("ficha.colecciones", esc(l.colecciones))}${fila("md5", `<code>${esc(l.md5)}</code>`)}
          ${fila("ficha.problemas", lista((d.problems || []).map(p => p.type || JSON.stringify(p))))}
        </dl>
        ${ids ? `<h3>${esc(t("ficha.ids"))}</h3><dl class="dl">${ids}</dl>` : ""}
        ${clas ? `<h3>${esc(t("ficha.clas"))}</h3><dl class="dl">${clas}</dl>` : ""}
        <h3>${esc(t("ficha.torrents"))}</h3>${torr ? `<div class="torrs">${torr}</div><p class="peq gris">${esc(t("sem.nota"))}</p>` : `<p class="gris">${esc(t("ficha.sin_t"))}</p>`}
        <div class="comu" id="comu"></div>
      </div><div>${tapa(l)}</div></div>`;
    pintarComunidad(l.md5); marcarSembrados();
  } catch (e) { $("#ficha").innerHTML = `<div class="vacio">${esc(e.message)}</div>`; }
}

