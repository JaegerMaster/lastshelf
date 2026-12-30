/* ================================================================ ajustes */
const CAMPOS = ["metodo_descarga","servidor","servidor_clave","qbit_url","qbit_usuario","qbit_clave","carpeta","categoria","carpeta_piezas","calibre_folder"];
const CASILLAS = ["nombres_legibles", "piezas", "extras", "estadisticas_anonimas", "check_updates"];
async function cargarAjustes() {
  cabsFijas($("#p-ajustes"));
  const c = await api("/api/config");
  CAMPOS.forEach(k => $("#c-" + k).value = c[k] || "");
  $("#c-donar_gb").value = c.donar_gb || "";
  CASILLAS.forEach(k => $("#c-" + k).checked = c[k] !== false);
  calibreNow(); await revisarMetodo(); verSeccionQbit(); verFondo(); sucio(false);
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
$("#p-ajustes").addEventListener("input", e => { if (e.target.matches(CAMPOS_AJ())) sucio(true); });
$("#p-ajustes").addEventListener("change", e => { if (e.target.matches(CAMPOS_AJ())) sucio(true); });
$("#c-descartar").onclick = async () => { await cargarAjustes(); $("#c-msg").textContent = ""; };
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
  const u = await api("/api/update" + (now ? "?now=1" : ""));
  UPDATE = u; paintUpdate(); return u;
}
function paintUpdate() {
  const u = UPDATE; if (!u) return;
  $("#up-now").textContent = t("up.have", {v: u.current});
  const show = u.newer && (sessionStorage.getItem("update_later") !== u.latest);
  $("#update-bar").classList.toggle("oculto", !show); if (!show) return;
  $("#update-text").textContent = t("up.new", {v: u.latest, c: u.current});
  $("#update-go").textContent = t("up.go"); $("#update-go").classList.toggle("oculto", !u.can_install);
  $("#update-page").href = u.page; $("#update-page").textContent = t(u.can_install ? "up.page" : "up.get");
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
  $("#up-msg").textContent = "…"; sessionStorage.removeItem("update_later");
  try { const u = await checkUpdate(true); $("#up-msg").textContent = u.newer ? t("up.new", {v: u.latest, c: u.current}) : t("up.latest"); }
  catch (e) { $("#up-msg").textContent = t("up.fail", {e: e.message}); }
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

