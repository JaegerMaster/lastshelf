/* ================================================================ descargas
   Una página: Tus libros (lo que quieres y cómo va), Dona espacio (bloques que prestas) y Adopta un libro.
   Lee /api/lists, /api/plan (con «libros»), /api/library, /api/pieces, /api/my-pieces, /api/qbit/status y /api/task. */
// la colección legible de un torrent por un trozo de su ruta: la misma tabla que coleccion_de() en lastshelf.py
const COLECCIONES = [["zlib3", "Z-Library 3"], ["pilimi-zlib", "Z-Library"], ["/zlib/", "Z-Library"],
  ["libgen_rs_non_fic", "Libgen.rs non-fiction"], ["libgen_rs_fic", "Libgen.rs fiction"], ["libgen_li_fiction_rus", "Libgen.li Russian fiction"],
  ["libgen_li_fic", "Libgen.li fiction"], ["libgen_li_non_fic", "Libgen.li non-fiction"], ["libgen_li_comics", "Libgen.li comics"],
  ["libgen_li_magazines", "Libgen.li magazines"], ["duxiu", "DuXiu"], ["scihub", "Sci-Hub"], ["upload_files", "Community uploads"],
  ["nexusstc", "Nexus/STC"], ["magzdb", "MagzDB"], ["hathitrust", "HathiTrust"], ["/ia/", "Internet Archive"], ["ia2_", "Internet Archive"],
  ["libgen_li_standarts", "Libgen.li standards"], ["world_lending_library", "World Lending Library"]];  // igual que COLECCIONES en lastshelf.py
function coleccionDe(ruta) {
  ruta = String(ruta || "");
  for (const [trozo, nombre] of COLECCIONES) if (ruta.includes(trozo)) return nombre;
  const p = ruta.split("/"); let c = p.length > 1 ? p[p.length - 2] : "";
  if (c.endsWith("__aacid") && p[p.length - 1].split("__").length > 2) c = p[p.length - 1].split("__")[2];
  return c.replace(/[_-]/g, " ").trim().replace(/\b\w/g, x => x.toUpperCase());
}
const GB = 1024 ** 3;
const tn = (k, n, v) => t(n === 1 && TXT.es[k + ".1"] ? k + ".1" : k, {n: miles(n), ...v});  // singular si hay clave «.1»
const suma = (xs, f) => xs.reduce((a, x) => a + (+f(x) || 0), 0);
const enDescargas = () => location.hash.slice(1).split(/[/?]/)[0] === "download";
let D = {lista: "quiero", max: "", rodajas: false, agrupa: true, abiertos: new Map(), gb: null, adop: [], tarea: null};
let DD = null;  // datos de la última lectura

async function abrirDescargar() {
  D.opened = Date.now();
  if (FAST) paintD(); else $("#d-llamada").innerHTML = cargandoHtml("cargando");
  await refrescarD(true);
  if (!enDescargas()) return;  // te fuiste mientras cargaba: sin sondeo huérfano
  clearInterval(tSondeo);
  tSondeo = setInterval(() => { if (!refrescarD.on) refrescarD(false); }, 5000);
  if (!D.adop.length) cargarAdoptar(false);
}
/* What can take seconds (qBittorrent, My Books, the pieces you keep) is asked for on its own. The page shows right away
   what the app knows, and completes itself when each answer arrives. */
const SLOW = {
  qbit: {url: "/api/qbit/status", every: 4000, failed: e => ({error: e.message})},
  lib: {ask: () => getLibrary(), every: 30000, failed: () => ({libros: []})},
  mias: {url: "/api/my-pieces", every: 30000, failed: () => ({torrents: []})}};
let FAST = null;
const usesQbit = () => !MOTOR_PROPIO || !!(METODO && METODO.qbit_usado && METODO.qbit && METODO.qbit.ok);
async function askSlow(k, now) {
  const s = SLOW[k];
  if (s.busy) { s.again ||= now; return; }
  if (!now && Date.now() - (s.t || 0) < s.every) return;
  s.busy = true; s.again = false;
  const before = CHANGES, v = await (s.ask ? s.ask() : api(s.url)).catch(s.failed), old = before !== CHANGES;
  s.busy = false; s.t = Date.now();
  // a slow qBittorrent: the app did not know anything yet, and it is asked again soon
  if (v.updating && k === "qbit" && !v.version) { setTimeout(() => enDescargas() && askSlow(k, true), 1500); return; }
  if (!old || s.v === undefined) s.v = v;
  if (k === "qbit" && usesQbit()) marcarQbit(!v.error, v.version);
  if (enDescargas()) { paintD(); if (old || s.again) askSlow(k, true); }
}
// a torrent you just removed goes away now, not when qBittorrent answers
function dropTorrent(btih) {
  const other = x => (x.hash || x.btih).toLowerCase() !== btih.toLowerCase();
  if (SLOW.qbit.v?.torrents) SLOW.qbit.v.torrents = SLOW.qbit.v.torrents.filter(other);
  if (FAST?.piezas?.torrents) FAST.piezas.torrents = FAST.piezas.torrents.filter(other);
}
async function refrescarD(todo) {
  if (refrescarD.on) refrescarD.again = true;
  else refrescarD.on = (async () => {
    try { do { refrescarD.again = false; await readD(); } while (refrescarD.again); } finally { refrescarD.on = null; }
  })();
  if (usesQbit()) askSlow("qbit", todo);
  askSlow("lib", todo); askSlow("mias", todo);
  return refrescarD.on;
}
async function readD() {
  const own = MOTOR_PROPIO, asked = revisarMetodo().then(() => { if (own !== MOTOR_PROPIO && enDescargas()) refrescarD(true); });
  if (!localStorage.getItem("metodo")) await asked;  // the first time we do not know yet what downloads
  let before, listas, rules, plan, tarea, piezas, cfg;
  do {
    before = CHANGES;
    [listas, rules, plan, tarea, piezas, cfg] = await Promise.all([api("/api/lists").catch(() => LISTAS), api("/api/rules").catch(() => ({})), api("/api/plan").catch(() => ({})),
      api("/api/task").catch(() => ({})), api("/api/pieces").catch(() => null), FAST ? FAST.cfg : api("/api/config").catch(() => ({}))]);
  } while (before !== CHANGES);
  if (!SENDING) LISTAS = listas;
  FAST = {rules, plan: plan || {}, tarea: tarea || {}, piezas, cfg};
  if (D.gb == null) D.gb = +cfg.donar_gb || 100;
  D.skip ||= cfg.donate_skip || [];
  const antes = D.tarea; D.tarea = tarea.activa ? tarea.nombre : null;
  if (antes && !D.tarea && enDescargas()) setTimeout(() => refrescarD(true), 300);  // acabó: volver a leer todo
  paintD();
  if (D.asked && !D.tarea) {  // you pressed Download and it had to look for sources first: is it too big to start alone?
    D.asked = false;
    if (tarea.datos?.confirm && enDescargas()) bajarD(true);
  }
  clearTimeout(refrescarD.rapido);
  if (tarea.activa) refrescarD.rapido = setTimeout(() => enDescargas() && refrescarD(false), 1500);
}
function paintD() {
  if (!FAST) return;
  const qbit = usesQbit() ? SLOW.qbit.v : null, lib = SLOW.lib.v || {libros: []}, {porMd5, unnamed, extras} = byBook(lib.libros || []);
  // the catalog said they were in those torrents, and the file list says no: asking for them again brings nothing
  const missing = new Set(FAST.piezas?.sin_libro || []);
  DD = {...FAST, unnamed, missing, listas: LISTAS, qbit, lib: porMd5, mias: SLOW.mias.v, waiting: !SLOW.lib.v || qbit === undefined, extras, tor: torrentsD(FAST.piezas, qbit)};
  if (enDescargas()) { pintarLibros(); pintarDonar(); }
}
// your books by md5, and how many extras each torrent brought. The page is painted every few seconds: only if the list changed
function byBook(books) {
  if (byBook.of === books) return byBook.last;
  const porMd5 = {}, extras = {}, unnamed = new Set();  // unnamed: torrents with files that cannot be told yet which book they are
  for (const x of books) {
    const key = String(x.clave || "").toLowerCase(), m = (x.libro?.md5 || x.md5_calc || (ES_MD5.test(key) ? key : "")).toLowerCase(), h = (x.hash || "").toLowerCase();
    if (m && !porMd5[m]) porMd5[m] = x; else if (!m && h) unnamed.add(h);
    if (x.extra && h) extras[h] = (extras[h] || 0) + 1;
  }
  byBook.of = books;
  return byBook.last = {porMd5, extras, unnamed};
}
// todos los torrents (motor y qBittorrent) por btih
function torrentsD(piezas, qbit) {
  const tor = {};
  for (const x of (piezas && piezas.torrents) || []) tor[x.btih.toLowerCase()] = {via: "motor", btih: x.btih, ruta: x.ruta, tengo: x.tengo_bytes, quiero: x.quiero_bytes,
    libros: x.libros, listos: x.listos, pares: x.pares, seeds: x.seeds, bajada: x.bajada, subida: x.subida, dado: x.subido_total, fallo: x.fallo || "", errores: x.errores, empieza: !!x.empieza, whole: x.tipo === "completo",
    donado: !!(x.bloques_donados || x.donado), md5s: x.libros_md5 || [], conserva: x.conserva, paquete: x.paquete_bytes, bloques: x.bloques || [], estado: x.checking ? "checking" : ""};
  for (const x of (qbit && qbit.torrents) || []) tor[x.hash.toLowerCase()] = {via: "qbit", btih: x.hash, ruta: x.name, nombre: x.name, tengo: x.size * x.progress, quiero: x.size,
    libros: 0, listos: 0, pares: (x.num_seeds || 0) + (x.num_leechs || 0), seeds: x.num_seeds, bajada: x.dlspeed, subida: x.upspeed, dado: x.uploaded,
    fallo: /error|missingFiles/.test(x.state) ? x.state : "", donado: !!x.donado, whole: !!x.whole, md5s: [], estado: x.state};
  return tor;
}
const falloD = x => x.via === "qbit" && TXT.es["e." + x.fallo] ? t("e." + x.fallo) : trMsg(x.fallo);
const bajandoT = x => !x.fallo && (x.empieza || (x.libros ? x.listos < x.libros : x.quiero > 0 && x.tengo < x.quiero));

const waitingT = x => bajandoT(x) && !x.pares && !x.bajada;  // nobody who has it is connected
const checkingT = x => x.via === "motor" && x.estado === "checking" && bajandoT(x);  // reading what it already had: what it has seems to go down
const unknownT = x => bajandoT(x) && !(x.quiero > 0);  // the list of files has not arrived: how much it is, is not known

/* Is that book in what this torrent brings? You can have the torrent for another book, or for a block that you lend. */
function bringsBook(tr, md5) {
  if (!tr) return false;
  if (tr.whole) return true;
  if (tr.via === "motor") return tr.md5s.includes(md5);
  return DD.waiting || !!DD.lib[md5]?.hash || DD.unnamed.has(tr.btih.toLowerCase()) || /meta|checking|moving|allocating/i.test(tr.estado || "");
}

/* ---------- tus libros ---------- */
// cada libro de la lista con su estado: k (clave), r (rango para «lo que hay que mirar primero»), html
function estadoLibro(f, lista) {
  const st = (k, r, html) => ({k, r, html}), tr = f.tor, p = f.p;
  if (tr && tr.fallo) return st("fallo", 0, estado("mal", t("d.e.fallo", {e: falloD(tr)})));
  if (lista === "no_quiero") return st("no", 9, estado("gris", t("d.e.no")));
  if (!f.x && !tr && DD.waiting) return st("espera", 3, `<span class="st st-gris"><span class="girando" aria-hidden="true"></span>${esc(t("d.e.espera"))}</span>`);
  if (!f.x && p && (p.estado === "sin_torrent" || !tr && DD.missing.has(p.btih))) return st("sin", 1, estado("mal", t("d.e.sin")));
  if (tr && checkingT(tr)) return st("bajando", 5, estado("gris", t("d.e.checking")));
  if (tr && !f.x && waitingT(tr)) return st("bajando", 5, estado("gris", t("d.e.waiting")));
  if (tr && !f.x && (tr.empieza || unknownT(tr))) return st("bajando", 5, estado("baja", t("d.e.empieza")));
  if (tr && bajandoT(tr) && !tr.empieza) return st("bajando", 5, `<span class="st st-baja">${ico("down")}${tam(tr.tengo, tr.quiero)}</span>`);
  if (tr) return tr.pares ? st("comparte", 7, estado("ok", t("d.e.comparte", {n: miles(tr.pares)}))) : st("solo", 6, estado("ok", t("d.e.solo")));
  if (f.x) return st("disco", 6, estado("ok", t("d.e.disco")));
  if (p) { const s = DD.semillas[p.btih];
    return p.estado === "paquete" ? st("listo", 4, estado("baja", t("d.e.paquete"))) : st("listo", 4, estado("baja", s != null ? t("d.e.listo", {s: miles(s)}) : t("d.e.listo0"))); }
  return DD.tarea.activa && DD.tarea.nombre === "Calcular plan" ? st("buscando", 3, estado("gris", t("d.e.buscando"))) : st("nuevo", 3, estado("gris", t("d.e.nuevo")));
}
function filasLibros(lista = D.lista) {
  const pl = DD.plan.libros || {}; DD.semillas = {};
  for (const x of DD.plan.torrents || []) if (x.btih) DD.semillas[x.btih.toLowerCase()] = x.seeders;
  return Object.entries(DD.listas[lista] || {}).map(([m, desc]) => {
    const md5 = m.toLowerCase(), x = DD.lib[md5], p = pl[md5], l = (x && x.libro) || {}, [dt, da] = String(desc || "").split(" — ");
    const h = ((x && x.hash) || (p && p.btih) || "").toLowerCase(), tor = h && ((x && x.hash) || bringsBook(DD.tor[h], md5)) ? DD.tor[h] : null;
    const f = {md5, x, p, tor, titulo: l.titulo || (dt && dt !== md5 ? dt : "") || (x ? x.archivo : ""), autor: l.autor || da || "",
      formato: ((x && x.formato) || l.extension || "").toUpperCase(), ruta: (p && p.ruta) || (tor && tor.ruta) || (x && x.torrent) || "",
      bytes: (p && p.bytes) || (x && x.tamano) || 0, extras: h ? DD.extras[h] || 0 : 0};
    f.col = (p && p.coleccion) || (f.ruta ? coleccionDe(f.ruta) : "");
    f.e = estadoLibro(f, lista);
    return f;
  });
}
function celdaDe(f) {
  if (f.e.k === "sin") return `<span class="gris">${esc(t("d.de.sin"))}</span>`;
  if (!f.col) return `<span class="tenue">–</span>`;
  const mas = f.extras ? ` <span class="chip" title="${esc(t("d.de.extras", {n: miles(f.extras)}))}">+${miles(f.extras)}</span>` : "";
  const porBtih = DD.planPorBtih ||= new Map((DD.plan.torrents || []).map(x => [x.btih, x]));  // DD es nuevo en cada lectura
  const paq = f.p && f.p.estado === "paquete", tor = f.tor && f.tor.paquete ? f.tor.paquete : f.p ? porBtih.get(f.p.btih)?.bytes_torrent : 0;
  return (paq ? `<span class="st">${ico("pkg")}${esc(tor ? t("d.de.paquete", {c: f.col, b: humanoE(tor)}) : f.col)}</span>` : esc(f.col)) + mas +
    (f.ruta && !paq ? `<div class="mono peq gris corta" title="${esc(f.ruta)}">${esc(nombreCorto(nombreArchivo(f.ruta)))}</div>` : "");
}
/* What the plan can still bring: the books you marked and the ones from your rules that are not here or on their way.
   null = there is no plan, or your lists or rules changed after it was made. */
function leftD() {
  const r = DD.plan.resumen, ts = (DD.plan.torrents || []).filter(x => x.btih);
  if (!r || DD.plan.desactualizado) return null;
  const hs = new Set(); let books = 0, bytes = 0, named = 0;
  for (const [md5, p] of Object.entries(DD.plan.libros || {})) {
    if (p.estado === "sin_torrent") continue;
    named++;
    if (DD.lib[md5] || DD.missing.has(p.btih) || bringsBook(DD.tor[p.btih], md5)) continue;
    books++; bytes += p.bytes || 0; hs.add(p.btih);
  }
  // some files have another name in their torrent (not the md5): those are told by the torrent, if you do not have it yet
  const rest = Math.max(0, r.archivos - named), others = rest ? ts.filter(x => !DD.tor[x.btih.toLowerCase()] && !hs.has(x.btih.toLowerCase())) : [];
  if (others.length) { books += Math.min(rest, suma(others, x => x.archivos) || rest); others.forEach(x => { hs.add(x.btih.toLowerCase()); bytes += x.bytes || 0; }); }
  if (books >= r.archivos) return {n: 0, libros: books, bytes: r.bytes, piezas: Math.max(r.bytes_piezas || 0, r.bytes || 0), torrents: r.torrents};
  const xs = ts.filter(x => hs.has(x.btih.toLowerCase()));
  return {n: 0, libros: books, bytes, piezas: suma(xs, x => x.bytes_piezas || x.bytes) || bytes, torrents: hs.size};
}
// what Download would bring: with «the first N», the first N torrents of the plan, packages included, as the program does
function seleccionD() {
  const n = Math.max(0, Math.floor(+D.max || 0)), left = leftD();
  if (!n || !left) return left;
  const xs = (DD.plan.torrents || []).filter(x => x.btih).slice(0, n);
  return {n, libros: suma(xs, x => x.archivos), bytes: suma(xs, x => x.bytes), piezas: suma(xs, x => x.bytes_piezas || x.bytes), torrents: xs.length};
}
/* The state of your downloads. Download is always there, the last one, in the same place. When it cannot be used it is off,
   and the text next to it says why and what to do. */
function llamadaD(fs) {
  if (D.lista !== "quiero") fs = filasLibros("quiero");
  const de = k => fs.filter(f => f.e.k === k), sin = de("sin"), bajan = de("bajando"), pending = [...de("nuevo"), ...de("listo"), ...de("espera")];
  const plan = DD.plan, tr = DD.tarea, r = plan.resumen || {}, fresh = !!plan.resumen && !plan.desactualizado, tsBajan = [...new Set(bajan.map(f => f.tor))];
  const boton = (dato, texto, icono) => `<button class="btn" type="button" ${dato}>${icono ? ico(icono) : ""}${esc(texto)}</button>`;
  const buscar = boton("data-d-buscar", t("d.buscar"), "search"), parar = boton("data-d-parar", t("desc.parar"));
  const irBuscar = `<a class="btn" href="#search">${ico("search")}${esc(t("ir.buscar"))}</a>`, ajustes = `<a class="btn" href="#settings">${ico("gear")}${esc(t("nav.ajustes"))}</a>`;
  // «Detalles» va siempre primero en la llamada cuando hay un plan (también mientras baja o sin nada pendiente)
  const det = r.archivos ? `<button class="btn" type="button" data-d-det aria-expanded="${!!D.detAbierto}">${esc(t(D.detAbierto ? "d.detalles.no" : "d.detalles"))}</button>` : "";
  /* go: what Download brings; true = yes, but how much is not known yet; false = off */
  const ll = (tipo, titulo, texto, go, acc = "", op) => aviso2(tipo, ...(D.lista === "no_quiero" ? [t("d.ll.no.t"), t("d.ll.no.p") + (go ? "" : " " + t("d.ll.no.off", {r: op?.why || titulo}))] : [titulo, texto]), det + acc +
    `<button class="btn pri" type="button" data-d-bajar ${go ? "" : "disabled"}>${ico("down")}${esc(go?.libros ? tn("d.bajar", go.libros) : t("d.bajar.0"))}${go?.piezas ? ` <span class="d-peso">(${esc(humanoE(go.piezas))})</span>` : ""}</button>`, D.lista === "no_quiero" ? {} : op);
  const last = trMsg((tr.log || []).slice(-1)[0] || "").trim(), then = tr.nombre === "Calcular plan" ? "" : t("d.ll.then");
  if (tr.activa && (tr.nombre === "Calcular plan" || tr.datos?.step === "check"))
    return ll("todo", tn("d.ll.buscando.t", Math.max(1, pending.length)), [last, then, t("d.ll.buscando.p")].filter(Boolean).join(" · "), false, parar, {icono: "girando", why: t("d.off.task")});
  if (tr.activa) return ll("todo", trMsg(tr.nombre), [last || t("en_marcha"), t("d.off.task")].join(" · "), false, parar, {icono: "girando", why: t("d.off.task")});
  const rules = (DD.rules.incluir || []).length + (DD.rules.siempre || []).length;
  if (!fs.length && !rules) return ll("idle", t("d.ll.vacia.t"), t("d.ll.vacia.p"), false, irBuscar);  // nothing to look for
  const left = fresh ? seleccionD() : null, all = suma(tsBajan, x => x.quiero);
  const progreso = !bajan.length ? "" : tsBajan.some(checkingT) ? t("d.ll.checking.t") : all > 0 ? tn("d.ll.bajando.t", bajan.length, {a: humanoE(suma(tsBajan, x => x.tengo)), b: humanoE(all)}) :
    tsBajan.some(waitingT) ? tn("d.ll.waiting.t", bajan.length) : tn("d.ll.asking.t", bajan.length);
  // is there something that can still be downloaded? With an old plan, the books that are not here, and whatever the rules may find
  const some = fresh ? left.libros > 0 : pending.length > 0 || rules > 0;
  if (some && DD.waiting && fresh && Date.now() - D.opened < 8000) return ll("todo", t("d.ll.espera.t"), t("d.ll.espera.p"), false, "", {icono: "girando"});
  if (some && MOTOR_PROPIO && DD.piezas?.disponible === false) return ll("warn", t("d.off.engine.t"), t("d.off.engine"), false, ajustes);
  if (some && !MOTOR_PROPIO && DD.qbit?.error) {
    const e = trMsg(DD.qbit.error);  // it can have answered: that it does not let us in, or an error
    return /contrase|password|senha/i.test(e) ? ll("warn", t("d.off.login.t"), t("d.off.login"), false, ajustes)
      : /err[oa]r? \d{3}/i.test(e) ? ll("warn", e, t("d.off.qerr"), false, ajustes) : ll("warn", t("d.off.qbit.t"), t("d.off.qbit"), false, ajustes);
  }
  const failed = tr.fin === "error" && !D.errVisto && !/^ERROR: (No has elegido nada|stopped)/.test((tr.log || []).slice(-1)[0] || "");
  if (failed) return ll("warn", t("d.ll.error.t"), last.replace(/^ERRO(R)?: /, "") + (some ? "" : " " + t(bajan.length ? "d.off.all" : "d.off.here") + "."), some && (left || true), some ? buscar : "");
  // plan enorme que se baja por partes, solo (v1.4.5): su estado y el botón para pararlo o seguir
  const a = plan.auto || {}, AUTO = {downloading: ["todo", "auto.on"], full: ["warn", "auto.full"], done: ["ready", "auto.done"], stopped: ["idle", "auto.stopped"]}[a.state];
  if (a.total && AUTO && fresh && !(a.state === "done" && some)) {
    const texto = [t("auto.n", {n: miles(a.books || 0), t: miles(a.total)}), progreso, a.on ? t("auto.alone") : a.state === "stopped" ? t("auto.resume") : ""].filter(Boolean).join(" · ");
    return ll(AUTO[0], t(AUTO[1]), texto, a.state === "stopped", a.on ? boton('data-d-auto=""', t("auto.stop")) : "");
  }
  if (!fresh && some) return ll("todo", pending.length ? tn("d.ll.nuevos.t", pending.length) : t(plan.resumen ? "d.ll.cambio.t" : "d.ll.reglas.t"), [t("d.ll.nuevos.p"), progreso].filter(Boolean).join(" · "),
    rules ? true : {libros: pending.length}, buscar);
  if (some) {
    const paq = r.paquetes_incluidos && r.paquetes_incluidos.torrents, titulo = tn("d.ll.listos.t", left.libros, {b: humanoE(left.bytes)}) + (sin.length ? " · " + tn("d.ll.sin.t", sin.length) : "");
    const texto = [sin.length === 1 ? t("d.ll.sin.p", {t: sin[0].titulo || sin[0].md5}) : sin.length ? t("d.ll.sin.pn", {n: miles(sin.length)}) : "",
      t("d.ll.listos.p", {p: humanoE(left.piezas), t: miles(left.torrents)}), paq ? t("d.ll.paq") : "", progreso].filter(Boolean).join(" ");
    return ll(sin.length || paq ? "warn" : "ready", titulo, texto, left);
  }
  if (bajan.length) {
    const why = t("d.off.all"), looking = tsBajan.some(waitingT) && tsBajan.every(x => waitingT(x) || unknownT(x));
    if (looking) return ll("todo", tn("d.ll.waiting.t", bajan.length), t("d.ll.waiting.p"), false, "", {why});
    if (tsBajan.every(unknownT)) return ll("todo", t("d.ll.empieza.t"), t("d.ll.empieza.p"), false, "", {why});
    return ll("todo", progreso, `${vel(suma(tsBajan, x => x.bajada), suma(tsBajan, x => x.subida))} · ${esc(t("d.ll.pares", {n: miles(suma(tsBajan, x => x.pares))}))} · ${esc(why)}`, false, "", {html: true, why});
  }
  if (DD.waiting && pending.length) return ll("todo", t("d.ll.espera.t"), t("d.ll.espera.p"), false, "", {icono: "girando"});
  if ((r.contenedores?.archivos || r.sin_posicion?.archivos)) return ll("warn", t("d.off.pkg.t"), t("d.off.pkg"), false, ajustes);
  if (sin.length) return ll("warn", tn("d.ll.sin.t", sin.length), sin.length === 1 ? t("d.ll.sin.p", {t: sin[0].titulo || sin[0].md5}) : t("d.ll.sin.pn", {n: miles(sin.length)}), false, buscar);
  if (pending.length) return ll("warn", tn("d.off.left.t", pending.length), t("d.off.left"), false, buscar);
  if (fresh && !r.archivos) return ll("warn", t("d.off.none.t"), t("d.off.none"), false, buscar);
  return ll("idle", t("d.ll.nada.t"), tn("d.ll.nada.p", fs.length || r.archivos || 0), false, irBuscar);
}
function resumenLibros(fs) {
  const n = k => fs.filter(f => f.e.k === k).length;
  if (D.lista === "no_quiero") return t("d.r.no", {n: miles(fs.length)});
  return [[fs.length, "d.r.quiero"], [n("nuevo") + n("buscando"), "d.r.nuevos"], [n("listo"), "d.r.listos"], [n("bajando"), "d.r.bajando"],
    [n("comparte") + n("solo") + n("disco"), "d.r.comparte"], [n("sin"), "d.r.sin"]].filter(([v], i) => v || !i).map(([v, k]) => t(k, {n: miles(v)})).join(" · ");
}
function pintarLibros() {
  const sec = $("#d-libros"), fs = filasLibros(), plan = DD.plan;
  const nq = Object.keys(DD.listas.quiero || {}).length, nn = Object.keys(DD.listas.no_quiero || {}).length;
  const seg = `<div class="seg d-seg" role="group">${[["quiero", "listas.quiero", nq], ["no_quiero", "listas.no", nn]].map(([k, c, n]) =>
    `<button type="button" class="${D.lista === k ? "activo" : ""}" aria-pressed="${D.lista === k}" data-d-lista="${k}">${esc(t(c))} · ${miles(n)}</button>`).join("")}</div>`;
  ponerCab(sec, {id: "d-libros", icono: "books", titulo: t("d.libros"), resumen: esc(resumenLibros(fs)), controles: seg});
  const r = plan.resumen || {};
  if (D.detAbierto == null && (fs.some(f => f.e.k === "sin") || (r.paquetes_incluidos && r.paquetes_incluidos.torrents))) D.detAbierto = true;
  $("#d-llamada").innerHTML = llamadaD(fs);
  pintarDetalles(fs);
  if (!fs.length) { $("#t-d-libros").innerHTML = ""; $("#d-nota").innerHTML = ""; return; }
  tablaOrdenable({id: "t-d-libros", nombre: t("d.n.libros"), limite: 5, clave: f => f.md5, filas: fs,
    porDefecto: (a, b) => a.e.r - b.e.r || norm(a.titulo).localeCompare(norm(b.titulo)),
    cols: [
      {k: "t", titulo: t("d.c.libro"), orden: f => norm(f.titulo || f.md5), html: f => `<a class="corta d-tit" href="#book/${esc(f.md5)}" title="${esc(f.titulo || f.md5)}">${f.titulo ? esc(f.titulo) : `<span class="mono peq">${esc(f.md5)}</span>`}</a>${f.autor || f.formato ? `<div class="peq gris corta">${esc([f.autor, f.formato].filter(Boolean).join(" · "))}</div>` : ""}`},
      {k: "c", titulo: t("d.c.de"), orden: f => norm(f.col), html: celdaDe},
      {k: "b", titulo: t("tabla.tamano"), num: true, orden: f => f.bytes, html: f => f.bytes ? esc(humanoE(f.bytes)) : `<span class="tenue">–</span>`},
      {k: "e", titulo: t("d.c.estado"), orden: f => f.e.k === "comparte" || f.e.k === "solo" ? 10 + (f.tor ? f.tor.pares : 0) : f.e.r, html: f => f.e.html},
      {k: "x", titulo: "", clase: "d-acc", html: f => (f.tor && !f.tor.donado ? `<button class="ib" type="button" data-d-soltar="${esc(f.tor.btih)}" data-via="${f.tor.via}" data-nombre="${esc(f.tor.nombre || nombreCorto(nombreArchivo(f.tor.ruta)))}" title="${esc(t("d.l.soltar"))}" aria-label="${esc(t("d.l.soltar"))}">${ico("ban")}</button>` : "") +
        `<button class="x" type="button" data-d-quitar="${esc(f.md5)}" title="${esc(t("quitar"))}" aria-label="${esc(t("quitar"))}">×</button>`},
    ]});
  const quiero = new Set(Object.keys(DD.listas.quiero || {}).map(m => m.toLowerCase())), no = new Set(Object.keys(DD.listas.no_quiero || {}).map(m => m.toLowerCase()));
  const deReglas = Object.keys(plan.libros || {}).filter(m => !quiero.has(m) && !no.has(m)).length;
  $("#d-nota").innerHTML = D.lista === "quiero" && deReglas && !plan.desactualizado ? `${esc(t("d.nota.reglas", {n: miles(deReglas)}))} <a href="#rules">${esc(t("d.nota.ver"))}</a>` : "";
}
/* notas del plan en Detalles: una lista con icono, sin cajas de color (lo de «sin torrent» ya lo dicen la llamada y la tabla) */
function notasPlan(r) {
  const n = (tipo, icono, html) => `<li class="d-nota-${tipo}">${ico(icono)}<span>${html}</span></li>`, xs = [];
  if (r.part) xs.push(n("ojo", "alert", `<b>${esc(t("plan.part", {n: miles(r.archivos), t: miles(r.part.total_books), b: humanoE(r.part.total_bytes)}))}</b> ${esc(t("plan.part2"))}${r.part.package_books ? " " + esc(t("plan.part_paq", {n: miles(r.part.package_books)})) : ""}`));
  if (r.paquetes_incluidos && r.paquetes_incluidos.torrents) xs.push(n("mal", "alert", esc(t("plan.paq_incl", {t: r.paquetes_incluidos.torrents, b: humanoE(r.paquetes_incluidos.bytes), n: miles(r.paquetes_incluidos.archivos_elegidos)}))));
  if (r.piezas && r.piezas.archivos) xs.push(n("info", "puzzle", esc(t("plan.piezas", {n: miles(r.piezas.archivos), b: humanoE(r.piezas.bytes)}))));
  if (r.contenedores && r.contenedores.archivos) xs.push(n("ojo", "pkg", esc(t("plan.paquetes", {n: miles(r.contenedores.archivos), b: humanoE(r.contenedores.bytes), t: r.contenedores.torrents}))));
  if (r.sin_posicion && r.sin_posicion.archivos) xs.push(n("ojo", "alert", esc(t("plan.sin_pos", {n: miles(r.sin_posicion.archivos), b: humanoE(r.sin_posicion.bytes)}))));
  return xs.length ? `<ul class="d-notas">${xs.join("")}</ul>` : "";
}
function pintarDetalles(fs) {
  const caja = $("#d-detalles"), p = DD.plan, r = p.resumen;
  caja.classList.toggle("oculto", !D.detAbierto || D.lista !== "quiero");
  if (caja.classList.contains("oculto")) return;  // plegado: se pinta al abrirlo
  if (caja.contains(document.activeElement) && document.activeElement.matches("input")) return;  // no pisar lo que se está escribiendo
  const s = r ? seleccionD() : null;
  caja.innerHTML = (r ? `<div class="cifras">
    <div class="caja"><div class="gris peq">${esc(t("plan.archivos"))}</div><div class="num-grande">${miles(r.archivos)}</div></div>
    <div class="caja" title="${esc(t("plan.piezas_ayuda"))}"><div class="gris peq">${esc(t("plan.bajar"))}</div><div class="num-grande">${r.bytes_piezas > r.bytes ? (r.piezas_exactas ? "" : "≤ ") + humanoE(r.bytes_piezas) : humanoE(r.bytes)}</div>${r.bytes_piezas > r.bytes ? `<div class="peq gris">${esc(t("plan.libros_pesan", {b: humanoE(r.bytes)}))}</div>` : ""}</div>
    <div class="caja"><div class="gris peq">${esc(t("plan.torrents"))}</div><div class="num-grande">${miles(r.torrents)}</div></div>
    <div class="caja"><div class="gris peq">${esc(t("plan.ahorras"))}</div><div class="num-grande">${humanoE(Math.max(0, r.bytes_torrents_completos - Math.max(r.bytes, r.bytes_piezas || 0)))}</div></div></div>
    ${notasPlan(r)}` : "") +
    `<label class="peq check"><input type="checkbox" id="contenedores" ${D.paquetes ? "checked" : ""}> <span>${esc(t("desc.contenedores"))}<span class="info" tabindex="0" data-texto="${esc(t("tip.paquete"))}" aria-label="${esc(t("tip.paquete"))}">?</span></span></label>
    <div class="d-primeros peq"><label for="d-max">${esc(t("desc.primeros"))}</label> <input type="number" id="d-max" min="1" step="1" class="num" value="${esc(D.max)}">
      <span>${esc(t("d.primeros2"))}</span><span class="info" tabindex="0" data-texto="${esc(t("d.primeros.tt"))}" aria-label="${esc(t("d.primeros.tt"))}">?</span>
      <span class="gris" id="d-max-sel">${s && s.n ? esc(t("d.primeros.sel", {n: miles(s.n), l: miles(s.libros), b: humanoE(s.bytes), t: miles(s.torrents)})) : ""}</span></div>
    <p class="gris peq">${p.creado ? esc(t("plan.del", {f: p.creado})) + " · " : ""}<button type="button" class="enlace" data-d-log>${esc(t("motor.registro"))}</button></p>
    <div class="log${D.log ? "" : " oculto"}" id="d-log">${esc(DD.tarea.nombre ? trMsg(DD.tarea.nombre) + "\n" + trLog(DD.tarea.log) : trLog((DD.piezas && DD.piezas.log) || []))}</div>
    <div id="t-d-grupos" class="d-grupos"></div>`;
  if (r && r.grupos && r.grupos.length) tablaOrdenable({id: "t-d-grupos", nombre: t("d.n.colecciones"), limite: 15, filas: r.grupos,
    porDefecto: (a, b) => b[3] - a[3],  // las que más pesan primero, como antes
    cols: [{k: "g", titulo: t("plan.coleccion"), orden: x => norm(x[0]), html: x => esc(x[0])},
      {k: "t", titulo: t("plan.torrents"), num: true, orden: x => x[1], html: x => miles(x[1])},
      {k: "a", titulo: t("plan.archivos"), num: true, orden: x => x[2], html: x => miles(x[2])},
      {k: "b", titulo: t("tabla.tamano"), num: true, orden: x => x[3], html: x => esc(humanoE(x[3]))}]});
}
async function buscarFuentes() {
  D.errVisto = false;
  try { await api("/api/plan", {contenedores: !!D.paquetes}); } catch (e) { return aviso(e.message); }
  refrescarD(false);
}
/* unseen: the plan was just made by the same press, so this is the first time you see how much it is */
async function bajarD(unseen) {
  const r = DD.plan.resumen || {}, max = Math.max(0, Math.floor(+D.max || 0)), fresh = !!DD.plan.resumen && !DD.plan.desactualizado, s = fresh ? seleccionD() : null;
  // la llamada solo enseña la parte de ahora: antes de seguir solo con todo, decir cuánto es en total
  const question = !fresh ? "" : r.part && !max && !stoppedD() ? t("plan.confirm_big", {n: miles(r.part.total_books), b: humanoE(r.part.total_bytes)})
    : unseen ? t("d.conf.size", {n: miles(s.libros || r.archivos), b: humanoE(s.piezas || r.bytes)}) : "";
  if (question && !(await confirmar(question))) return;
  D.errVisto = false;
  try { await api("/api/download", {max_torrents: max, check: true, contenedores: !!D.paquetes}); D.asked = !fresh; aviso(t(fresh ? "d.ok.bajar" : "d.ok.check")); } catch (e) { return aviso(e.message); }
  refrescarD(true);
}
// a plan in parts that you stopped was already accepted once
const stoppedD = () => (DD.plan.auto || {}).state === "stopped";

/* ---------- dona espacio ---------- */
// bloques donados (y, si se piden, los trozos que compartes por tus libros), agrupados por colección
function bloquesD() {
  const mias = {}; for (const x of (DD.mias && DD.mias.torrents) || []) mias[x.btih.toLowerCase()] = x;
  const titulo = {}; for (const [m, x] of Object.entries(DD.lib)) if (x.hash && x.motivo === "quiero") (titulo[x.hash.toLowerCase()] = titulo[x.hash.toLowerCase()] || []).push(x.libro?.titulo || x.archivo);
  const des = md5 => { const x = DD.lib[md5]; return x?.libro?.titulo || String((DD.listas.quiero || {})[md5] || "").split(" — ")[0] || md5; };
  return Object.entries(DD.tor).map(([h, x]) => {
    const rodaja = !x.donado && (x.md5s.length || x.libros > 0 || x.conserva || x.via === "qbit");
    if (!x.donado && !(rodaja && D.rodajas)) return null;
    const nombre = x.nombre || nombreCorto(nombreArchivo(x.ruta));
    const col = x.via === "qbit" ? (x.ruta.includes("/") ? coleccionDe(x.ruta) : "") : coleccionDe(x.ruta);  // qBittorrent solo da el nombre
    return {...x, h, rodaja: !x.donado, nombre, col: col || t("d.don.otros"), mia: mias[h], para: x.md5s.length ? x.md5s.map(des) : titulo[h] || []};
  }).filter(Boolean);
}
function gruposD(bs) {
  const grupos = new Map();
  for (const b of bs) {
    if (!grupos.has(b.col)) grupos.set(b.col, []);
    grupos.get(b.col).push(b);
  }
  return [...grupos].map(([col, bs]) => {
    const donados = bs.filter(b => !b.rodaja);
    return {col, bs, donados, rodaja: !donados.length, tengo: suma(bs, b => b.tengo), quiero: suma(bs, b => b.quiero),
      pares: Math.min(...bs.map(b => b.pares || 0)), bajada: suma(bs, b => b.bajada), subida: suma(bs, b => b.subida),
      dado: suma(bs, b => b.dado), fallo: bs.some(hayFalloD)};
  });
}
const paresD = n => `<span class="d-par${n ? "" : " c-ojo"}">${ico("peers")}${miles(n)}</span>`;
const fuenteDonar = rodaja => `<span class="d-fuente${rodaja ? " d-fuente-rodaja" : ""}">${esc(t(rodaja ? "d.don.tuyos" : "d.don.donado"))}</span>`;
function rangoD(b) {
  const m = b.mia; if (!m || !m.rangos || !m.rangos.length) return "";
  const [a, z] = m.rangos[0];
  return esc(t("d.don.rango", {a: miles(a), b: miles(z), t: miles(m.total)})) + (m.rangos.length > 1 ? ` <span class="chip">+${m.rangos.length - 1}</span>` : "");
}
function accionesBloque(b) {
  const mapa = b.mia && b.mia.rangos ? `<a class="ib" href="${esc(enlaceMapa(b.mia))}" target="_blank" rel="noopener" title="${esc(t("gu.ver"))}" aria-label="${esc(t("gu.ver"))}">${ico("map")}</a>` : "";
  // a slice stops with its book. If the book is no longer in your list, this is where it can be stopped
  const wanted = b.md5s.length ? b.md5s.some(m => LISTAS.quiero[m] !== undefined) : b.para.length > 0;
  if (b.rodaja && !wanted) return mapa + `<button class="ib" type="button" data-d-soltar="${esc(b.btih)}" data-via="${b.via}" data-nombre="${esc(b.nombre)}" title="${esc(t("d.l.soltar"))}" aria-label="${esc(t("d.l.soltar"))}">${ico("x")}</button>`;
  if (b.rodaja) return mapa + `<button class="ib" type="button" disabled title="${esc(t("d.don.rodaja.tt"))}" aria-label="${esc(t("d.don.rodaja.tt"))}">${ico("x")}</button>`;
  const q = b.via === "qbit" ? `data-quitar-qbit="${esc(b.btih)}" data-nombre="${esc(b.nombre)}"` : `data-d-quitar-b="${esc(b.btih)}" data-nombre="${esc(b.nombre)}"`;
  return mapa + `<button class="ib" type="button" ${q} title="${esc(t("d.don.parar"))}" aria-label="${esc(t("d.don.parar"))}">${ico("x")}</button>`;
}
// «Bloque 2 de 48 · m_1111000»: qué parte del torrent guardas, y el archivo en pequeño
const etiquetaBloque = b => b.bloques && b.bloques.length
  ? `<span>${esc(b.bloques.map(([n, de]) => t("d.don.bloque", {b: miles(n + 1), t: miles(de)})).join(", "))}</span> <span class="mono peq gris corta" title="${esc(b.ruta)}">${esc(b.nombre)}</span>`
  : `<span class="mono corta" title="${esc(b.ruta)}">${esc(b.nombre)}</span>`;
const nombreBloque = b => `${etiquetaBloque(b)}${b.rodaja && b.para.length ? ` <span class="chip">${esc(t("d.don.para", {t: b.para[0]}))}${b.para.length > 1 ? " +" + (b.para.length - 1) : ""}</span>` : ""}${waitingT(b) ? `<div>${estado("gris", t("d.e.waiting"))}</div>` : ""}${b.fallo ? `<div>${estado("mal", falloD(b))}</div>` : ""}<div class="peq gris">${rangoD(b)}</div>`;
function nombreFilaDonar(f) {
  if (!f.bs) return D.agrupa
    ? `${fuenteDonar(f.rodaja)} ${nombreBloque(f)}`
    : `<div class="d-titulo-donar"><b>${esc(f.col)}</b> ${fuenteDonar(f.rodaja)}</div>${nombreBloque(f)}`;
  return `<div class="d-titulo-donar"><button type="button" class="d-abre" data-d-abre="${esc(f.col)}" aria-expanded="${!!abiertoD(f)}">${ico("chev", "chev")}<b>${esc(f.col)}</b></button>
    <span class="gris peq">${esc(tn("d.don.bloques", f.bs.length))}</span>${f.donados.length ? fuenteDonar(false) : ""}${f.bs.length > f.donados.length ? fuenteDonar(true) : ""}${f.bs.every(waitingT) ? estado("gris", t("d.e.waiting")) : ""}${f.fallo ? estado("mal", "") : ""}</div>`;
}
function accionesFilaDonar(f) {
  if (!f.bs) return accionesBloque(f);
  if (f.donados.length < 2) return "";
  const titulo = esc(t("d.don.parar.g"));
  return `<button class="ib" type="button" data-d-parar-g="${esc(f.col)}" title="${titulo}" aria-label="${titulo}">${ico("x")}</button>`;
}
function pintarDonar() {
  const sec = $("#d-donar"), bs = bloquesD(), don = bs.filter(b => !b.rodaja), rod = bs.filter(b => b.rodaja);
  const tengo = suma(don, b => b.tengo), viene = suma(don, b => Math.max(0, b.quiero - b.tengo)), limite = (+D.gb || 0) * GB, nb = don.filter(bajandoT).length;
  const escribiendo = sec.contains(document.activeElement) && document.activeElement.matches("input");
  if (!escribiendo) {
    novatoD();
    ponerCab(sec, {id: "d-donar", icono: "heart", titulo: t("don.t"), resumen: esc(t("d.don.res", {h: humanoE(tengo), l: humanoE(limite), n: miles(nb)}))});
    // what you get and what you can leave out, before the button that brings it
    $("#d-pick").innerHTML = `<p class="gris peq">${esc(t("d.pick"))}</p>
      <div class="d-skip"><b>${esc(t("d.skip"))}</b>${["comics", "magazines", "papers"].map(k => `<label><input type="checkbox" data-d-skip="${k}" ${(D.skip || []).includes(k) ? "checked" : ""}> ${esc(t("d.skip." + k))}</label>`).join("")}<span class="gris peq">${esc(t("d.skip.help"))}</span></div>
      <div class="d-fill"><label class="d-limite"><span>${esc(t("d.don.limite"))}</span><input type="number" id="d-gb" min="0" step="any" class="num" value="${esc(D.gb)}"></label><span class="info" tabindex="0" data-texto="${esc(t("don.ayuda"))}" aria-label="${esc(t("don.ayuda"))}">?</span>
      <button class="btn chico pri" type="button" data-d-llenar>${esc(t("d.don.llenar"))}</button></div>`;
  }
  if (MOTOR_PROPIO && DD.piezas && DD.piezas.disponible === false) {
    $("#d-uso").innerHTML = aviso2("warn", t("motor.sin_lt"));
    $("#d-totales").innerHTML = ""; $("#t-d-donar").innerHTML = ""; $(".d-agrupa").hidden = true;
    return;
  }
  const rodB = D.rodajas ? suma(rod, b => b.tengo) : 0, libre = Math.max(0, limite - tengo - viene), total = Math.max(1, tengo + viene + libre + rodB);
  const w = n => (100 * n / total).toFixed(2) + "%";
  $("#d-uso").innerHTML = `<div class="d-barra" role="img" aria-label="${esc(t("d.don.res", {h: humanoE(tengo), l: humanoE(limite), n: miles(nb)}))}"><i class="u-tengo" style="width:${w(tengo)}"></i><i class="u-viene" style="width:${w(viene)}"></i>${rodB ? `<i class="u-rodaja" style="width:${w(rodB)}"></i>` : ""}</div>
    <div class="d-leyenda peq"><span><i class="u-tengo"></i>${esc(t("d.don.tengo"))} <b class="num">${esc(humanoE(tengo))}</b></span><span><i class="u-viene"></i>${esc(t("d.don.viene"))} <b class="num">${esc(humanoE(viene))}</b></span><span><i class="u-libre"></i>${esc(t("d.don.libre"))} <b class="num">${esc(humanoE(libre))}</b></span>${rodB ? `<span><i class="u-rodaja"></i>${esc(t("d.don.rodajas.l"))} <b class="num">${esc(humanoE(rodB))}</b></span>` : ""}
    <label class="d-rodajas"><input type="checkbox" id="d-rodajas" ${D.rodajas ? "checked" : ""}> ${esc(t("d.don.rodajas"))}</label></div>`;
  $("#d-totales").innerHTML = don.length ? esc(t("d.don.tot", {b: tn("d.don.bloques", don.length), c: tn("d.don.cols", new Set(don.map(b => b.col)).size), n: miles(nb), v: "\u0000", d: humanoE(suma(don, b => b.dado))}))
    .replace("\u0000", vel(suma(don, b => b.bajada), suma(don, b => b.subida))) : "";
  pintarTablaDonar(bs);
}
function pintarTablaDonar(bs = bloquesD()) {
  const id = "t-d-donar", caja = $("#" + id);
  $(".d-agrupa").hidden = !bs.length;
  if (!bs.length && DD.waiting) { caja.innerHTML = cargandoHtml("cargando"); return; }
  if (!bs.length) { caja.innerHTML = vacioHtml("heart", esc(t("d.don.vacio"))); return; }
  const cols = [
    {k: "c", titulo: t("plan.coleccion"), orden: f => norm(f.col), html: nombreFilaDonar},
    {k: "b", titulo: t("d.c.bajado"), orden: f => +f.tengo || 0, html: f => f.quiero ? tam(f.tengo, f.quiero) : ""},
    {k: "p", titulo: t("d.c.pares"), orden: f => +f.pares || 0, html: f => paresD(f.pares)},
    {k: "v", titulo: t("d.c.vel"), orden: f => (+f.bajada || 0) + (+f.subida || 0), html: f => vel(f.bajada, f.subida)},
    {k: "d", titulo: t("d.c.dado"), num: true, orden: f => +f.dado || 0, html: f => esc(humanoE(f.dado))},
    {k: "x", titulo: "", clase: "d-acc", html: accionesFilaDonar},
  ];
  const colsBloque = [{k: "c", orden: b => norm(b.nombre)}, ...cols.slice(1)];
  const ordenBloque = (a, b) => (sinAcabarD(b) - sinAcabarD(a)) || a.nombre.localeCompare(b.nombre);
  const porDefecto = (a, b) => (a.rodaja - b.rodaja) || (hayFalloD(b) - hayFalloD(a)) || (sinAcabarD(b) - sinAcabarD(a))
    || ((+a.pares || 0) - (+b.pares || 0)) || a.col.localeCompare(b.col) || (!D.agrupa ? a.nombre.localeCompare(b.nombre) : 0);
  const foco = document.activeElement?.dataset.dAbre;
  tablaOrdenable({id, cols, nombre: t(D.agrupa ? "d.n.colecciones" : "d.n.torrents"), limite: 6,
    filas: D.agrupa ? gruposD(bs) : bs, porDefecto,
    hijas: D.agrupa ? g => abiertoD(g) ? [...g.bs].sort(ordenDe(id, colsBloque) || ordenBloque) : [] : undefined});
  if (foco) caja.querySelector(`[data-d-abre="${CSS.escape(foco)}"]`)?.focus({preventScroll: true});
}
// sin libros en la lista ni nada donado, Dona espacio y Adopta un libro empiezan plegadas (lo primero es buscar un libro)
function novatoD() {
  const nuevo = !Object.keys((DD.listas && DD.listas.quiero) || {}).length && !Object.values(DD.tor || {}).some(x => x.donado);
  for (const id of ["d-donar", "d-adoptar"]) PLEGADAS_DEF[nuevo ? "add" : "delete"](id);
}
const hayFalloD = b => !!(b.fallo || b.errores);
const abiertoD = g => D.abiertos.get(g.col) ?? g.fallo;  // cerrados salvo que algún bloque haya fallado
const sinAcabarD = x => x.quiero > 0 && x.tengo < x.quiero ? 1 : 0;  // «lo que aún baja, primero»
// the question before you stop donating: if files are going to stay, it says how much and where instead of promising that
// they go. If that is not known, or they are in qBittorrent (it leaves them), it promises nothing
async function askStop(text, btihs) {
  const s = btihs.length ? await api("/api/pieces/stays", {btihs}).catch(() => null) : null, ask = text.split("\n\n")[0];
  if (!s) return ask;
  return s.n ? ask + "\n\n" + t(s.deletes ? "d.don.stays.some" : "d.don.stays", {b: humano(s.bytes), c: s.folder}) : text;
}
const quitarBloque = btih => api("/api/pieces/remove", {btih});
async function llenarD() {
  const gb = +D.gb || 0; if (gb <= 0) return aviso(t("d.don.limite"));
  try { await api("/api/donate", {gb}); aviso(t("d.ok.donar")); } catch (e) { return aviso(e.message); }
  refrescarD(false);
}

/* ---------- adopta un libro: una rejilla de tarjetas y «Ver más» debajo ---------- */
const ADOP_N = 8;
async function cargarAdoptar(mas) {
  const r = DD && DD.plan.resumen, media = r && r.archivos ? Math.round((r.bytes_elegidos || r.bytes) / Math.max(1, r.archivos)) : 2 * 1024 * 1024;
  let a; try { a = await api(`/api/adopt?bytes=${media}&n=${ADOP_N}&piezas=1`); } catch (_) { a = {resultados: []}; }
  const ya = new Set(D.adop.map(l => l.md5)), nuevos = (a.resultados || []).filter(l => !ya.has(l.md5));
  if (mas && !nuevos.length) aviso(t("adop.nada"));
  D.adop = mas ? D.adop.concat(nuevos) : a.resultados || [];
  pintarAdoptar(mas ? D.adop.length - nuevos.length : 0);
}
function tarjetaAdop(l) {
  const on = LISTAS.quiero[l.md5] !== undefined, desc = esc(JSON.stringify(`${l.titulo || ""} — ${l.autor || ""}`.slice(0, 120)));
  return `<div class="d-tarjeta">${tapa(l, l.md5 ? "#book/" + l.md5 : "")}<div class="d-t-cuerpo">
    ${l.md5 ? `<a class="d-t-tit" href="#book/${esc(l.md5)}" title="${esc(l.titulo || "")}">${esc(l.titulo || t("sin_titulo"))}</a>` : `<span class="d-t-tit">${esc(l.titulo || t("sin_titulo"))}</span>`}
    <div class="peq gris">${esc([(l.extension || "").toUpperCase(), l.tamano ? humanoE(l.tamano) : ""].filter(Boolean).join(" · "))}</div>
    <div class="peq">${estado("ojo", t((l.adoptar && l.adoptar.seeders) === 1 ? "adop.seeders.1" : "adop.seeders", {s: miles(l.adoptar ? l.adoptar.seeders : 0)}))}</div>
    <div class="peq gris corta">${esc(coleccionDe(l.adoptar && l.adoptar.torrent))}</div>
    ${!l.md5 ? "" : `<button class="btn chico ${on ? "si" : ""}" type="button" data-adop data-lista="quiero" data-md5="${esc(l.md5)}" data-desc="${desc}">${on ? etiquetaLista("quiero", true) : esc(t("d.adop.boton"))}</button>`}</div></div>`;
}
function pintarAdoptar(desde) {
  const sec = $("#d-adoptar");
  novatoD();
  ponerCab(sec, {id: "d-adoptar", icono: "sprout", titulo: t("d.adop.t"), resumen: esc(t("adop.ayuda"))});
  $("#d-adop-lista").innerHTML = D.adop.length ? D.adop.map(tarjetaAdop).join("") : `<p class="gris peq">${esc(t("adop.nada"))}</p>`;
  $("#d-adop-mas").innerHTML = D.adop.length ? `<button class="enlace" type="button" data-d-adop-mas>${esc(t("d.adop.mas"))}</button>` : "";
  if (desde) { const c = $("#d-adop-lista").children[desde]; if (c) c.scrollIntoView({block: "nearest", behavior: "smooth"}); }
}

/* ---------- eventos de la página ---------- */
$("#p-descargar").addEventListener("click", async e => {
  const b = e.target.closest("button,[data-d-abre]"); if (!b || b.disabled) return;
  const d = b.dataset;
  if (d.dLista) { D.lista = d.dLista; TABLAS["t-d-libros"] && Object.assign(TABLAS["t-d-libros"], {k: null, todas: false}); return pintarLibros(); }
  if ("dBuscar" in d) { b.disabled = true; return buscarFuentes(); }
  if ("dBajar" in d) { b.disabled = true; await bajarD(); b.disabled = false; return; }
  if ("dParar" in d) { b.disabled = true; return api("/api/task/stop", {}).then(() => aviso(t("parando"))).catch(err => aviso(err.message)); }
  if ("dDet" in d) { D.detAbierto = !D.detAbierto; return pintarLibros(); }
  if ("dAuto" in d) { b.disabled = true; try { await api("/api/plan/auto", {on: !!d.dAuto}); } catch (err) { aviso(err.message); } return refrescarD(false); }
  if ("dLog" in d) { D.log = !D.log; $("#d-log").classList.toggle("oculto", !D.log); return; }
  if (d.dQuitar) {
    const coming = filasLibros().find(f => f.md5 === d.dQuitar.toLowerCase())?.e.k === "bajando";
    const saved = setList(d.dQuitar, D.lista, false); paintD();
    try { const {stopped, stays, rule} = await saved; aviso(rule ? t("d.ok.rule") : stays ? t(stays.whole ? "d.ok.whole" : stays.whole === false ? "d.ok.half" : "d.ok.file", {c: stays.stays}) : t(stopped ? "d.ok.stopped" : coming ? "d.ok.still" : "aviso.quitado", {s: t("d.don.rodajas")})); if (stopped) return refrescarD(true); } catch (err) { aviso(err.message); }
    return paintD();
  }
  if (d.dSoltar) {  // deja de compartir el torrent de ese libro; el archivo se queda en tu disco
    const qb = d.via === "qbit";
    if (!(await confirmar(t(qb ? "q.quitar_conf" : "motor.quitar.libros", {n: d.nombre})))) return;
    b.disabled = true;
    try {
      const r = qb ? await api("/api/qbit/remove", {hash: d.dSoltar}) : await quitarBloque(d.dSoltar); dropTorrent(d.dSoltar);
      aviso(t(qb ? "q.quitado" : "d.ok.soltar") + (r?.half ? " " + t("d.ok.rest", {c: r.half}) : ""));
    }
    catch (err) { b.disabled = false; return aviso(err.message); }
    return refrescarD(true);
  }
  if ("dLlenar" in d) return llenarD();
  if (d.dAbre) {
    D.abiertos.set(d.dAbre, b.getAttribute("aria-expanded") !== "true");
    return pintarTablaDonar();
  }
  if (d.dQuitarB) {
    b.disabled = true;
    const ask = await askStop(t("motor.quitar.donado", {n: d.nombre}), [d.dQuitarB]);
    b.disabled = false;
    if (!(await confirmar(ask))) return;
    b.disabled = true;
    try { const r = await quitarBloque(d.dQuitarB); dropTorrent(d.dQuitarB); if (r?.half || r?.carpeta) aviso(t("d.ok.rest", {c: r.half || r.carpeta})); } catch (err) { b.disabled = false; return aviso(err.message); }
    return refrescarD(false);
  }
  if (d.dPararG) {
    const g = gruposD(bloquesD()).find(x => x.col === d.dPararG); if (!g || !g.donados.length) return;
    b.disabled = true;
    const ask = await askStop(t("d.don.parar.conf", {n: miles(g.donados.length), c: g.col}), g.donados.filter(x => x.via !== "qbit").map(x => x.btih));
    b.disabled = false;
    if (!(await confirmar(ask))) return;
    b.disabled = true;
    let rest = "";
    for (const x of g.donados) { try { const r = x.via === "qbit" ? await api("/api/qbit/remove", {hash: x.btih}) : await quitarBloque(x.btih); rest ||= r?.half || (x.via !== "qbit" && r?.carpeta) || ""; dropTorrent(x.btih); } catch (err) { aviso(err.message); } }
    if (rest) aviso(t("d.ok.rest", {c: rest}));
    return refrescarD(false);
  }
  if ("dAdopMas" in d) { b.disabled = true; return cargarAdoptar(true); }
});
$("#p-descargar").addEventListener("change", e => {
  const x = e.target;
  if (x.id === "contenedores") D.paquetes = x.checked;
  if (x.id === "d-rodajas") { D.rodajas = x.checked; pintarDonar(); }
  if (x.dataset.dSkip) {
    D.skip = [...document.querySelectorAll("[data-d-skip]:checked")].map(i => i.dataset.dSkip);
    api("/api/config", {donate_skip: D.skip}).then(() => aviso(t("d.skip.ok")), err => aviso(err.message));
  }
  if (x.id === "d-agrupa") { D.agrupa = x.checked; pintarTablaDonar(); }
});
$("#p-descargar").addEventListener("input", e => {
  const x = e.target;
  if (x.id === "d-gb") D.gb = x.value;
  if (x.id === "d-max") { D.max = x.value; $("#d-llamada").innerHTML = llamadaD(filasLibros());
    const s = seleccionD() || {}, sel = $("#d-max-sel");
    if (sel) sel.textContent = s.n ? t("d.primeros.sel", {n: miles(s.n), l: miles(s.libros), b: humanoE(s.bytes), t: miles(s.torrents)}) : ""; }
});
$("#p-descargar").addEventListener("change", e => { if (e.target.id === "d-gb") api("/api/config", {donar_gb: Math.max(0, +e.target.value || 0)}).catch(err => aviso(err.message)); });
$("#p-descargar").addEventListener("keydown", e => { if (e.key === "Enter" && e.target.id === "d-gb") { e.preventDefault(); D.gb = e.target.value; llenarD(); } });

/* pares y velocidad en la cabecera, en todas las páginas (solo en tu equipo) */
async function pintarVelCab() {
  const e = $("#vel-cab"); if (!INFO.local) return e.classList.add("oculto");
  if (pintarVelCab.busy) return;  // the last one has not come back: do not pile them up
  pintarVelCab.busy = true;
  let v; try { v = await api("/api/transfer"); } catch (_) { return e.classList.add("oculto"); } finally { pintarVelCab.busy = false; }
  e.innerHTML = `${ico("peers")}<span class="num">${miles(v.pares)}</span><span class="vc-vel">${vel(v.bajada, v.subida)}</span>`;
  e.title = t("d.cab.tt", {p: miles(v.pares)}); e.setAttribute("aria-label", e.title); e.classList.remove("oculto");
}
