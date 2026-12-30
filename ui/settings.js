/* ================================================================ ajustes */
const CAMPOS = ["metodo_descarga","servidor","servidor_clave","qbit_url","qbit_usuario","qbit_clave","carpeta","categoria","carpeta_piezas","calibre_folder"];
const CASILLAS = ["nombres_legibles", "piezas", "extras", "estadisticas_anonimas", "stats_outside", "check_updates"];
let EDITS = 0, LOADED = false;  // how many times you touched the form; until your settings arrive it cannot be touched nor saved
function lockSettings(on) { document.querySelectorAll(CAMPOS_AJ() + ",#c-guardar,#c-probar").forEach(e => e.disabled = on); }
async function cargarAjustes(again) {
  cabsFijas($("#p-ajustes"));
  const edits = EDITS;
  lockSettings(!LOADED);
  let c;
  if (unsaved("ajustes") && !again) { sucio(true); verSeccionQbit(); calibreNow(); verFondo(); return revisarMetodo(); }  // you had not saved: it is still there
  try { c = await api("/api/config"); } catch (e) { $("#c-msg").textContent = e.message; return; }
  if (LOADED && edits !== EDITS) return;  // you changed something meanwhile: it is not undone
  LOADED = true; lockSettings(false);
  CAMPOS.forEach(k => $("#c-" + k).value = c[k] || "");
  $("#c-donar_gb").value = c.donar_gb || "";
  CASILLAS.forEach(k => $("#c-" + k).checked = c[k] !== false);
  verSeccionQbit(); sucio(false);
  calibreNow(); verFondo(); await revisarMetodo();
}
async function calibreNow() {
  const c = await api("/api/calibre").catch(() => null), p = $("#cal-now"); if (!c) return;
  p.classList.toggle("oculto", !c.folder);
  p.innerHTML = !c.folder ? "" : c.problem ? estado("mal", t("cal.e." + c.problem)) : c.books ? estado("ok", tn("cal.n", c.books)) : estado("gris", t("cal.wait"));
}
// la barra de abajo avisa cuando hay cambios sin guardar
const CAMPOS_AJ = () => [...CAMPOS, ...CASILLAS, "donar_gb"].map(k => "#c-" + k).join(",");
function sucio(s) {
  $("#aj-barra").classList.toggle("sucia", s); $("#c-descartar").disabled = !s;
  if (s) $("#c-msg").textContent = t("aj.sin_guardar");
}
$("#p-ajustes").addEventListener("input", e => { if (e.target.matches(CAMPOS_AJ())) { EDITS++; sucio(true); } });
$("#p-ajustes").addEventListener("change", e => { if (e.target.matches(CAMPOS_AJ())) { EDITS++; sucio(true); } });
$("#c-descartar").onclick = async () => { await cargarAjustes(true); $("#c-msg").textContent = ""; };
// segundo plano y arranque con Windows
async function verFondo() {
  const f = await api("/api/background").catch(() => null);
  $("#aj-fondo").classList.toggle("oculto", !(f && f.available)); if (!f) return;
  $("#fon-auto").checked = f.autostart; $("#fon-ya").classList.toggle("oculto", !f.hidden && !f.tray); $("#fon-ocultar").classList.toggle("oculto", f.hidden || f.tray);
  if (f.tray) { $("#fon-ya").dataset.t = "fon.tray"; $("#fon-ya").textContent = t("fon.tray"); }
}
$("#fon-auto").onchange = async ev => {
  try { await api("/api/background", {autostart: ev.target.checked}); $("#fon-msg").textContent = t("fon.ok"); }
  catch (e) { ev.target.checked = !ev.target.checked; $("#fon-msg").textContent = t("aj.no_guardado", {e: e.message}); }
};
$("#fon-ocultar").onclick = async () => {
  $("#fon-ocultar").disabled = true; $("#fon-msg").textContent = t("fon.pasando"); let listo = false;
  try { await api("/api/background", {action: "hide"}); } catch (e) { $("#fon-msg").textContent = e.message; $("#fon-ocultar").disabled = false; return; }
  for (let i = 0; i < 50 && !listo; i++) { await new Promise(r => setTimeout(r, 1000)); listo = ((await api("/api/background").catch(() => null)) || {}).hidden; }
  $("#fon-ocultar").disabled = false; $("#fon-msg").textContent = t(listo ? "fon.listo" : "fon.no"); if (listo) verFondo();
};
$("#fon-salir").onclick = async () => {
  try { await api("/api/background", {action: "quit"}); $("#fon-msg").textContent = t("fon.cerrado"); $("#fon-ocultar").disabled = $("#fon-salir").disabled = $("#fon-auto").disabled = true; }
  catch (e) { $("#fon-msg").textContent = e.message; }
};
// updates: a notice at the top, and LastShelf.exe can replace itself
let UPDATE = null;
async function checkUpdate(now) {
  const late = now ? new Promise((_, no) => setTimeout(() => no(new Error(t("up.noanswer"))), 15000)) : null;
  const asked = api("/api/update" + (now ? "?now=1" : "")), u = await (late ? Promise.race([asked, late]) : asked);
  UPDATE = u; paintUpdate(); return u;
}
// "There is a new version", and how to get it if this copy does not replace itself
const newVersion = u => t("up.new", {v: u.latest, c: u.current}) + (u.can_install ? "" : " " + t("up.how." + (u.how || "source")));
const versionLink = u => t(u.can_install || u.how === "git" || u.how === "docker" ? "up.page" : "up.get");  // those do not download a file
function paintUpdate() {
  const u = UPDATE; if (!u) return;
  $("#up-now").textContent = t("up.have", {v: u.current});
  const show = u.newer && (sessionStorage.getItem("update_later") !== u.latest);
  $("#update-bar").classList.toggle("oculto", !show); if (!show) return;
  $("#update-text").textContent = newVersion(u);
  $("#update-go").textContent = t("up.go"); $("#update-go").classList.toggle("oculto", !u.can_install);
  $("#update-page").href = u.page; $("#update-page").textContent = versionLink(u);
}
$("#update-later").onclick = () => { sessionStorage.setItem("update_later", UPDATE.latest); paintUpdate(); };
$("#update-go").onclick = async () => {
  const text = $("#update-text"), go = $("#update-go"); go.disabled = true;
  try {
    if ((await api("/api/task")).activa) { text.textContent = t("up.busy"); go.disabled = false; return; }
    text.textContent = t("up.doing"); $("#update-later").classList.add("oculto");
    const r = await api("/api/update", {});
    for (let i = 0; i < 120; i++) {
      await new Promise(ok => setTimeout(ok, 1000));
      const u = await api("/api/update").catch(() => null);
      if (u && u.current === r.version) { location.reload(); return; }
    }
    text.textContent = t("up.slow");
  } catch (e) { text.textContent = t("up.fail", {e: e.message}); }
  go.disabled = false; $("#update-later").classList.remove("oculto");
};
$("#up-check").onclick = async () => {
  const b = $("#up-check"), msg = $("#up-msg");
  b.disabled = true; b.textContent = t("up.checking"); msg.textContent = ""; sessionStorage.removeItem("update_later");
  try {
    const u = await checkUpdate(true); msg.textContent = u.newer ? newVersion(u) : t("up.latest");
    if (u.newer) msg.insertAdjacentHTML("beforeend", u.can_install ? ` <button class="btn chico pri" type="button" id="up-go">${esc(t("up.go"))}</button>` : ` <a href="${esc(u.page)}" target="_blank" rel="noopener">${esc(versionLink(u))}</a>`);
    if ($("#up-go")) $("#up-go").onclick = () => { scrollTo({top: 0}); $("#update-go").click(); };
  } catch (e) { msg.textContent = t("up.nocheck", {e: e.message}); }
  b.disabled = false; b.textContent = t("up.check");
};
// con el motor propio elegido, los datos de qBittorrent sobran
function verSeccionQbit() {
  const sin = $("#c-metodo_descarga").value === "engine";
  $("#aj-qbit").classList.toggle("oculto", sin); $("#c-probar").classList.toggle("oculto", sin);
}
$("#c-metodo_descarga").onchange = verSeccionQbit;
async function guardarAjustes() {
  const c = {}; CAMPOS.forEach(k => c[k] = /clave/.test(k) ? $("#c-" + k).value : $("#c-" + k).value.trim());
  CASILLAS.forEach(k => c[k] = $("#c-" + k).checked);
  c.donar_gb = gbDonar();
  await api("/api/config", c); calibreNow(); sucio(false); $("#c-msg").textContent = t("aj.guardado");
}
// el límite de «Dona espacio» (donar_gb): número >= 0; vacío = 0 (sin fijar)
const gbDonar = () => Math.max(0, +$("#c-donar_gb").value || 0);
$("#c-guardar").onclick = async () => { try { await guardarAjustes(); iniciar(); } catch (e) { $("#c-msg").textContent = t("aj.no_guardado", {e: e.message}); } };
$("#c-probar").onclick = async () => {
  $("#c-msg").textContent = t("aj.probando");
  try { await guardarAjustes(); } catch (e) { $("#c-msg").textContent = t("aj.no_guardado", {e: e.message}); return; }
  try { const r = await api("/api/qbit/test", {}); $("#c-msg").textContent = t("aj.conectado", {v: r.version}); marcarQbit(true, r.version); }
  catch (e) { $("#c-msg").textContent = t("aj.no_conecta", {e: e.message}); marcarQbit(false); }
  await revisarMetodo();
};

