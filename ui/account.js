let APODO_MAPA = false;
async function pintarCuentaAjustes() {
  const caja = $("#aj-com"); if (!caja || !INFO.local) return;
  let yo;
  let manda = false;
  try { const c = await api("/api/config"); manda = !!c.estadisticas_anonimas; APODO_MAPA = manda && !!c.apodo_en_mapa; } catch (_) {}
  try { yo = await api("/api/community/me"); } catch (e) { caja.innerHTML = cabSeccion({id: "aj-com", icono: "chat", titulo: t("com.titulo")}) + `<p class="gris">${esc(t("com.no_disp"))}</p>`; aplicarPlegado(caja); return; }
  YO = yo;
  const enlaces = `<a href="https://thelastshelf.org/community/" target="_blank" rel="noopener">${esc(t("com.foro"))}</a> · <a href="https://thelastshelf.org/guardians/" target="_blank" rel="noopener">${esc(t("com.guardianes"))}</a>`;
  const cab = cabSeccion({id: "aj-com", icono: "chat", titulo: t("com.titulo"), resumen: esc(yo.sin_cuenta ? t("com.unirse.t") : yo.apodo || ""), controles: enlaces});
  caja.innerHTML = cab + (yo.sin_cuenta ? `
    <p class="gris peq" style="margin:0 0 12px">${esc(t("com.unirse.p"))}</p>
    <div class="co-dos">
      <div class="co-op"><b>${esc(t("co.nuevo"))}</b><span class="gris peq">${esc(t("co.nuevo.p"))}</span>
        <div class="fila"><input type="text" id="aj-com-apodo" maxlength="24" placeholder="${esc(t("com.apodo"))}" style="flex:1;min-width:0"><button class="btn pri" id="aj-com-crear">${esc(t("com.crear"))}</button></div></div>
      <div class="co-op"><b>${esc(t("co.ya"))}</b><span class="gris peq">${esc(t("co.ya.p"))}</span>
        <div class="fila"><input type="text" id="aj-com-token" placeholder="tls_…" style="flex:1;min-width:0" class="mono"><button class="btn" id="aj-com-usar">${esc(t("com.usar"))}</button></div></div>
    </div>
    <p class="gris peq" style="margin:12px 0 0">${ico("lock")} ${esc(t("co.privado"))}</p>` : `
    <div class="co-yo"><span class="co-av">${esc((yo.apodo || "?").slice(0, 1).toUpperCase())}</span>
      <div style="flex:1"><b>${esc(yo.apodo)}</b><div class="gris peq">${esc(t("co.conectado"))}</div></div>
      <button class="btn" id="aj-com-salir">${esc(t("com.salir"))}</button></div>
    <div class="co-opciones">
      <label><input type="checkbox" id="aj-com-ranking" ${yo.ranking ? "checked" : ""}><span><b>${esc(t("co.op.rank"))}</b><br><span class="gris peq">${esc(t("com.ranking"))}</span></span></label>
      <label><input type="checkbox" id="aj-com-mapa" ${APODO_MAPA ? "checked" : ""}><span><b>${esc(t("co.op.mapa"))}</b><br><span class="gris peq">${esc(t("gu.apodo"))}</span></span></label>
    </div>
    <details class="co-token"><summary>${ico("key")} ${esc(t("co.token"))}</summary>
      <p class="gris peq">${esc(t("com.token_p"))}</p>
      <div class="fila"><code class="mono peq oculto" id="aj-com-tk" style="word-break:break-all;flex:1">${esc(yo.token || "")}</code>
        <button class="btn" id="aj-com-ver">${esc(t("com.ver_token"))}</button><button class="btn" id="aj-com-copiar">${esc(t("com.copiar"))}</button></div>
    </details>`);
  aplicarPlegado(caja);
}
/** The key is the only way back to a nickname, and it is kept nowhere else: it is shown before it is deleted. */
function leaveCommunity(after) {
  const v = ventana(`<h2>${esc(t("leave.t"))}</h2><p class="dialogo-texto">${esc(t("leave.p"))}</p>
    <div class="fila"><code class="mono peq" style="word-break:break-all;flex:1;user-select:all">${esc(YO.token || "")}</code><button class="btn" type="button" data-copy>${esc(t("com.copiar"))}</button></div>
    <div class="modal-pie"><button class="btn pri" type="button" data-cerrar>${esc(t("kit.cancelar"))}</button><button class="btn" type="button" data-leave>${esc(t("leave.do"))}</button></div>`);
  v.querySelector("[data-copy]").onclick = async e => {
    const b = e.currentTarget;
    try { await navigator.clipboard.writeText(YO.token); b.textContent = t("com.copiado"); } catch { getSelection().selectAllChildren(v.querySelector("code")); }
  };
  v.querySelector("[data-leave]").onclick = async () => { v.cerrar(); try { await api("/api/community/leave", {}); after(); } catch (e) { aviso(e.message); } };
}
document.addEventListener("click", async ev => {
  const caja = $("#aj-com"); if (!caja || !caja.contains(ev.target)) return;
  const id = ev.target.id;
  const hacer = async (fn, ok) => { try { await fn(); if (ok) aviso(ok); pintarCuentaAjustes(); } catch (e) { aviso(e.message); } };
  if (id === "aj-com-crear") return hacer(() => api("/api/community/join", {apodo: $("#aj-com-apodo").value.trim()}), t("com.hola"));
  if (id === "aj-com-usar") return hacer(() => api("/api/community/token", {token: $("#aj-com-token").value.trim()}), t("com.hola"));
  if (id === "aj-com-salir") return leaveCommunity(pintarCuentaAjustes);
  if (id === "aj-com-ver") return $("#aj-com-tk").classList.toggle("oculto");
  if (id === "aj-com-copiar") { try { await navigator.clipboard.writeText(YO.token); aviso(t("com.copiado")); } catch (_) {} }
});
document.addEventListener("change", async ev => {
  if (ev.target.id !== "aj-com-ranking") return;
  try { await api("/api/c/settings", {ranking: ev.target.checked}); aviso(t(ev.target.checked ? "com.ranking_on" : "com.ranking_off")); } catch (e) { aviso(e.message); }
});
document.addEventListener("change", async ev => {
  if (ev.target.id !== "com-ranking") return;
  try { await api("/api/c/settings", {ranking: ev.target.checked}); aviso(t(ev.target.checked ? "com.ranking_on" : "com.ranking_off")); } catch (e) { aviso(e.message); }
});
document.addEventListener("click", async ev => {
  const caja = $("#comu"); if (!caja || !caja.contains(ev.target)) return;
  const md5 = caja.dataset.md5, el = ev.target, com = el.closest(".coment"), id = com && +com.dataset.id;
  const hacer = async (fn, ok) => { try { await fn(); if (ok) aviso(ok); pintarComunidad(md5); } catch (e) { aviso(e.message); } };
  if (el.id === "com-crear") return hacer(() => api("/api/community/join", {apodo: $("#com-apodo").value.trim()}), t("com.hola"));
  if (el.id === "com-usar") return hacer(() => api("/api/community/token", {token: $("#com-token").value.trim()}), t("com.hola"));
  if (el.id === "com-salir") return leaveCommunity(() => pintarComunidad(md5));
  if (el.id === "com-ver-token") return $("#com-token-caja").classList.toggle("oculto");
  if (el.id === "com-copiar") { try { await navigator.clipboard.writeText(YO.token); aviso(t("com.copiado")); } catch (_) {} return; }
  if (el.id === "com-publicar") {
    const texto = $("#com-texto").value.trim(); if (!texto) return;
    return hacer(async () => { const r = await api("/api/c/comment", {md5, texto}); if (r.pendiente) aviso(t("com.pendiente_p")); });
  }
  const vote = el.closest("[data-votar]"), report = el.closest("[data-reportar]");
  if ((vote || report) && (!YO || YO.sin_cuenta)) { aviso(t("com.need")); $("#com-apodo")?.focus(); return; }
  if (el.dataset.reportar) {
    const tipo = el.dataset.reportar;
    if (el.classList.contains("hecho")) return;
    const nota = tipo === "bad_metadata" || tipo === "wrong_book" ? ((await pedir(t("com.nota"))) || "") : "";
    return hacer(() => api("/api/c/report", {md5, tipo, nota}), t("com.gracias"));
  }
  if (!id) return;
  if (vote) return hacer(() => api("/api/c/vote", {id, valor: vote.classList.contains("on") ? 0 : +vote.dataset.votar}));
  if (el.hasAttribute("data-com-borrar")) return hacer(() => api("/api/c/delete", {id}));
  if (el.hasAttribute("data-com-marcar")) { const motivo = (await pedir(t("com.marcar_p"))) || ""; return hacer(() => api("/api/c/flag", {id, motivo}), t("com.gracias")); }
  if (el.hasAttribute("data-com-editar")) {
    const nuevo = await pedir(t("com.editar"), com.querySelector(".texto").textContent); if (!nuevo) return;
    return hacer(() => api("/api/c/edit", {id, texto: nuevo}));
  }
});

