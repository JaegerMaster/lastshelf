let LANG = localStorage.getItem("idioma") || (navigator.language || "en").slice(0, 2);  // el de tu navegador
if (!TXT[LANG]) LANG = "en";
let MOTOR_PROPIO = localStorage.getItem("metodo") === "engine";  // se confirma al arrancar (revisarMetodo)
function t(k, v) {
  let s = (MOTOR_PROPIO ? TXT[LANG]["m:" + k] : null) ?? TXT[LANG][k] ?? TXT.es[k] ?? k;
  if (v) for (const [a, b] of Object.entries(v)) s = s.split("{" + a + "}").join(b);
  return s;
}
function traducirPagina() {
  document.documentElement.lang = LANG;
  document.querySelectorAll("[data-t]").forEach(e => e.textContent = t(e.dataset.t));
  document.querySelectorAll("[data-th]").forEach(e => e.innerHTML = t(e.dataset.th));
  document.querySelectorAll("[data-tp]").forEach(e => e.placeholder = t(e.dataset.tp));
  document.querySelectorAll("[data-tt]").forEach(e => e.title = t(e.dataset.tt));
  document.querySelectorAll("[data-tip]").forEach(e => { e.dataset.texto = t(e.dataset.tip); e.setAttribute("aria-label", e.dataset.texto); });
  $("#idioma").value = LANG; paintUpdate();
}
let NOMBRES_IDIOMA = null;
function nombreIdioma(c) {
  if (!c || c === "?") return "?";
  try { NOMBRES_IDIOMA = NOMBRES_IDIOMA || new Intl.DisplayNames([LOCALES[LANG]], {type: "language"}); const n = NOMBRES_IDIOMA.of(c); return n && n !== c ? `${n[0].toUpperCase()}${n.slice(1)} [${c}]` : c; }
  catch { return c; }
}
const nombreTipo = c => t("t." + (c || ""));

/* ================================================================ utilidades */
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const humano = n => { n = +n || 0; for (const u of ["B","KB","MB","GB","TB","PB"]) { if (n < 1024 || u === "PB") return (u === "B" ? n : n.toFixed(1)) + u; n /= 1024; } };
const miles = n => (+n || 0).toLocaleString(LOCALES[LANG]);
const norm = s => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
let INFO = {local:false}, LISTAS = {quiero:{}, no_quiero:{}}, REGLAS = {incluir:[], excluir:[], siempre:[]};
let ultimaBusqueda = null, tSondeo = null, PESTANA = "todo";

/* Mensajes que llegan del programa (siempre en español): se traducen aquí al idioma elegido. */
const MSG = [
  ["^Calcular plan$", "Calculate plan", "Calcular plano"],
  ["^Descargar libros$", "Download books", "Baixar livros"],
  ["^(\\d+) torrent\\(s\\) ya los tienes en qBittorrent: se quedan ahí\\.$", "You already have $1 torrent(s) in qBittorrent: they stay there.", "Você já tem $1 torrent(s) no qBittorrent: ficam lá."],
  ["^El motor de Last Shelf bajará solo lo elegido a (.+)\\.$", "Last Shelf's engine will download only what you picked to $1.", "O motor do Last Shelf vai baixar só o escolhido para $1."],
  ["^Listos: ([\\d.,]+)\\. Sin lista de archivos todavía: ([\\d.,]+) \\(el motor los sigue buscando solo\\)\\.$", "Ready: $1. Still without a file list: $2 (the engine keeps looking for them by itself).", "Prontos: $1. Ainda sem lista de arquivos: $2 (o motor continua procurando sozinho)."],
  ["^Se baja en segundo plano y después se sigue compartiendo mientras Last Shelf esté abierto\\.$", "It downloads in the background and then keeps being shared while Last Shelf is open.", "Baixa em segundo plano e depois continua sendo compartilhado enquanto o Last Shelf estiver aberto."],
  ["^En tu disco solo quedan (.+) para prestar: uso eso\\.$", "Your disk only has $1 left to lend: I'll use that.", "No seu disco só restam $1 para emprestar: uso isso."],
  ["^Listo\\. Los baja y comparte el motor de Last Shelf \\(los completos, en (.+)\\) mientras lo tengas abierto\\. Míralo en thelastshelf\\.org/map\\. ¡Gracias!$", "Done. Last Shelf's engine downloads and shares them (the whole ones, in $1) while it's open. See it at thelastshelf.org/map. Thank you!", "Pronto. O motor do Last Shelf baixa e compartilha (os completos, em $1) enquanto estiver aberto. Veja em thelastshelf.org/map. Obrigado!"],
  ["^Te tocan (\\d+) pedazo\\(s\\), (.+) en total, de los torrents con menos seeders:$", "You get $1 piece(s), $2 in total, from the torrents with fewest seeders:", "Você recebe $1 pedaço(s), $2 no total, dos torrents com menos seeders:"],
  ["^  (.+) · completo · (.+) · (\\d+) seeders$", "  $1 · whole · $2 · $3 seeders", "  $1 · inteiro · $2 · $3 seeders"],
  ["^  (.+) · bloque (\\d+) de (\\d+) · (.+) · (\\d+) seeders$", "  $1 · block $2 of $3 · $4 · $5 seeders", "  $1 · bloco $2 de $3 · $4 · $5 seeders"],
  ["^No puedo escribir en la carpeta (.+)\\. Elige otra en Ajustes\\.$", "I can't write to the folder $1. Choose another one in Settings.", "Não consigo escrever na pasta $1. Escolha outra em Ajustes."],
  ["^No cabe en (.+): hacen falta (.+) y quedan (.+) libres\\.$", "It doesn't fit in $1: $2 needed, $3 free.", "Não cabe em $1: são necessários $2 e restam $3 livres."],
  ["^Listo: (.+)$", "Ready: $1", "Pronto: $1"],
  ["^Torrent completo: (.+)$", "Whole torrent ready: $1", "Torrent completo: $1"],
  ["^  ! (.+): viene así en el torrent, pero no es igual al del catálogo\\.$", "  ! $1: that's how it comes in the torrent, but it doesn't match the catalog's.", "  ! $1: vem assim no torrent, mas não é igual ao do catálogo."],
  ["^(\\d+) libro\\(s\\) más venían completos en esas piezas: los guardo también como extras\\.$", "$1 more book(s) came whole in those pieces: I'm keeping them too, as extras.", "Mais $1 livro(s) vieram inteiros nessas peças: guardo também como extras."],
  ["^(.+): borraste su carpeta, así que dejo de compartirlo\\.$", "$1: you deleted its folder, so I'm no longer sharing it.", "$1: você apagou a pasta, então deixo de compartilhar."],
  ["^(.+): ya puedo seguir\\.$", "$1: I can continue now.", "$1: já posso continuar."],
  ["^(.+): (.+)\\. Lo reintento cada 30 segundos\\.$", "$1: $2. Retrying every 30 seconds.", "$1: $2. Tento de novo a cada 30 segundos."],
  ["^no queda espacio en el disco$", "the disk is full", "não há espaço no disco"],
  ["^no tengo permiso para escribir en esa carpeta$", "no permission to write to that folder", "sem permissão para escrever nessa pasta"],
  ["^falta un archivo o la carpeta$", "a file or the folder is missing", "falta um arquivo ou a pasta"],
  ["^el disco no está listo$", "the disk isn't ready", "o disco não está pronto"],
  ["^el disco está protegido contra escritura$", "the disk is write-protected", "o disco está protegido contra gravação"],
  ["^error de disco (\\d+)$", "disk error $1", "erro de disco $1"],
  ["^Enviar a qBittorrent$", "Send to qBittorrent", "Enviar ao qBittorrent"],
  ["^Donar espacio$", "Donate space", "Doar espaço"],
  ["^Nombres legibles$", "Readable names", "Nomes legíveis"],
  ["^Inventario$", "Inventory", "Inventário"],
  ["^Enviando tus reglas al servidor\\.\\.\\.$", "Sending your rules to the server...", "Enviando suas regras ao servidor..."],
  ["^  (.+?): ([\\d.,]+) registros revisados, ([\\d.,]+) elegidos$", "  $1: $2 records checked, $3 chosen", "  $1: $2 registros verificados, $3 escolhidos"],
  ["^Plan listo: ([\\d.,]+) archivos, (.+?), ([\\d.,]+) torrents\\.$", "Plan ready: $1 files, $2, $3 torrents.", "Plano pronto: $1 arquivos, $2, $3 torrents."],
  ["^No has elegido nada todavía: marca libros con «Quiero» o crea reglas\\.$", "You haven't chosen anything yet: mark books with “Want” or create rules.", "Você ainda não escolheu nada: marque livros com «Quero» ou crie regras."],
  ["^Primero calcula el plan\\.$", "Calculate the plan first.", "Calcule o plano primeiro."],
  ["^Tus reglas o listas cambiaron desde que calculaste el plan: vuelve a calcularlo\\.$", "Your rules or lists changed after you calculated the plan: calculate it again.", "Suas regras ou listas mudaram depois de calcular o plano: calcule de novo."],
  ["^Motor de piezas: (\\d+) libro\\(s\\) de (\\d+) paquete\\(s\\)\\. Bajará solo sus piezas, los dejará en (.+) y compartirá esas piezas mientras Last Shelf esté abierto\\.$", "Piece engine: $1 book(s) from $2 package(s). It will download only their pieces, put them in $3 and share those pieces while Last Shelf is open.", "Motor de peças: $1 livro(s) de $2 pacote(s). Vai baixar só as peças, deixá-los em $3 e compartilhar essas peças enquanto o Last Shelf estiver aberto."],
  ["^Conectado a qBittorrent (.+)\\.$", "Connected to qBittorrent $1.", "Conectado ao qBittorrent $1."],
  ["^No pude poner nombres legibles: (.*)$", "Couldn't set readable names: $1", "Não consegui pôr nomes legíveis: $1"],
  ["^qBittorrent bajará solo lo elegido y después lo seguirá compartiendo mientras esté abierto\\.$", "qBittorrent will download only what you chose and keep sharing it while it is open.", "O qBittorrent vai baixar só o escolhido e continuar compartilhando enquanto estiver aberto."],
  ["^  añadidos ([\\d.,]+) de ([\\d.,]+) torrents\\.\\.\\.$", "  added $1 of $2 torrents...", "  adicionados $1 de $2 torrents..."],
  ["^Esperando la lista de archivos de ([\\d.,]+) torrents \\(puede tardar unos minutos\\)\\.\\.\\.$", "Waiting for the file list of $1 torrents (may take a few minutes)...", "Esperando a lista de arquivos de $1 torrents (pode levar alguns minutos)..."],
  ["^  ! (.+): el libro no está dentro de este torrent \\(el catálogo de AA se equivoca a veces\\); no se baja nada de él\\.$", "  ! $1: the book is not inside this torrent (the catalog is sometimes wrong); nothing is downloaded from it.", "  ! $1: o livro não está neste torrent (o catálogo às vezes erra); nada é baixado dele."],
  ["^  ok (.+): ([\\d.,]+) de ([\\d.,]+) archivos \\((.+)\\)$", "  ok $1: $2 of $3 files ($4)", "  ok $1: $2 de $3 arquivos ($4)"],
  ["^Listos: ([\\d.,]+)\\. Sin lista de archivos todavía: ([\\d.,]+) \\(quedan parados; vuelve a lanzar la descarga más tarde y se completan\\)\\.$", "Ready: $1. Still without a file list: $2 (left paused; send again later and they will complete).", "Prontos: $1. Ainda sem lista de arquivos: $2 (ficam parados; envie de novo mais tarde e se completam)."],
  ["^Listos: ([\\d.,]+)\\.$", "Ready: $1.", "Prontos: $1."],
  ["^Ya donas (.+): no cabe nada más en (.+) GB\\.$", "You already donate $1: nothing else fits in $2 GB.", "Você já doa $1: não cabe mais nada em $2 GB."],
  ["^No encontré torrents que quepan en ese espacio\\.$", "I didn't find torrents that fit in that space.", "Não encontrei torrents que caibam nesse espaço."],
  ["^Voy a añadir (\\d+) torrent\\(s\\), (.+) en total, empezando por los que tienen menos seeders:$", "Adding $1 torrent(s), $2 in total, starting with the least seeded:", "Vou adicionar $1 torrent(s), $2 no total, começando pelos com menos seeders:"],
  ["^Listo\\. qBittorrent los bajará completos \\(categoría «(.+)»\\) y los compartirá\\. ¡Gracias!$", "Done. qBittorrent will download them whole (category “$1”) and share them. Thank you!", "Pronto. O qBittorrent vai baixá-los inteiros (categoria «$1») e compartilhá-los. Obrigado!"],
  ["^([\\d.,]+) archivos reconocibles\\. Consultando el catálogo\\.\\.\\.$", "$1 recognizable files. Looking them up in the catalog...", "$1 arquivos reconhecíveis. Consultando o catálogo..."],
  ["^  ([\\d.,]+) de ([\\d.,]+)$", "  $1 of $2", "  $1 de $2"],
  ["^Inventario guardado en (.+)$", "Inventory saved to $1", "Inventário salvo em $1"],
  ["^No existe la carpeta (.+)$", "Folder doesn't exist: $1", "A pasta não existe: $1"],
  ["^  no pude renombrar (.+): error (\\d+)$", "  couldn't rename $1: error $2", "  não consegui renomear $1: erro $2"],
  ["^Nombres legibles: (\\d+) renombrados, (\\d+) sin cambio\\. (\\d+) torrent\\(s\\) ya no están en qBittorrent: se saltaron\\.$", "Readable names: $1 renamed, $2 unchanged. $3 torrent(s) are no longer in qBittorrent: skipped.", "Nomes legíveis: $1 renomeados, $2 sem mudança. $3 torrent(s) não estão mais no qBittorrent: pulados."],
  ["^Nombres legibles: (\\d+) renombrados, (\\d+) sin cambio\\.$", "Readable names: $1 renamed, $2 unchanged.", "Nomes legíveis: $1 renomeados, $2 sem mudança."],
  ["^Listo \\(por piezas\\): (.+)$", "Ready (by pieces): $1", "Pronto (por peças): $1"],
  ["^ERROR con (\\S+): (.*)$", "ERROR with $1: $2", "ERRO com $1: $2"],
  ["^no pude buscar libros de regalo: (.*)$", "couldn't look for extra books: $1", "não consegui buscar livros extras: $1"],
  ["^(\\d+) libro\\(s\\) más venían completos en esas piezas: van a la carpeta «Extras»\\.$", "$1 more book(s) came whole in those pieces: they go to the “Extras” folder.", "Mais $1 livro(s) vieram inteiros nessas peças: vão para a pasta «Extras»."],
  ["^motor de piezas: (.*)$", "piece engine: $1", "motor de peças: $1"],
  ["^ya hay una tarea en marcha: (.+)$", "a task is already running: $1", "já há uma tarefa em andamento: $1"],
  ["^qBittorrent rechazó el acceso: revisa usuario y contraseña en Ajustes\\.$", "qBittorrent refused access: check the username and password in Settings.", "O qBittorrent recusou o acesso: veja usuário e senha em Ajustes."],
  ["^qBittorrent respondió con error (\\d+)\\.$", "qBittorrent answered with error $1.", "O qBittorrent respondeu com erro $1."],
  ["^No encuentro qBittorrent en (\\S+)\\. ¿Está abierto y con la interfaz web activada \\(Herramientas → Opciones → Interfaz web\\)\\?$", "Can't find qBittorrent at $1. Is it open, with the Web UI turned on (Tools → Options → Web UI)?", "Não encontro o qBittorrent em $1. Está aberto e com a interface web ativada (Ferramentas → Opções → Interface web)?"],
  ["^Para bajar libros de dentro de paquetes falta libtorrent: abre una terminal y ejecuta «pip install libtorrent»\\.$", "To get books from inside packages you need libtorrent: open a terminal and run “pip install libtorrent”.", "Para baixar livros de dentro de pacotes falta o libtorrent: abra um terminal e rode «pip install libtorrent»."],
  ["^Ese libro no está \\(¿sigue bajando o lo moviste\\?\\)\\.$", "That book isn't there (still downloading, or did you move it?).", "Esse livro não está lá (ainda baixando ou você o moveu?)."],
  ["^Ese archivo no es de tus libros\\.$", "That file isn't one of your books.", "Esse arquivo não é dos seus livros."],
  ["^El archivo todavía no está en disco \\(¿sigue bajando\\?\\)\\.$", "The file isn't on disk yet (still downloading?).", "O arquivo ainda não está no disco (ainda baixando?)."],
  ["^Por seguridad solo abro formatos de libro; usa «Mostrar en carpeta»\\.$", "For safety I only open book formats; use “Show in folder”.", "Por segurança só abro formatos de livro; use «Mostrar na pasta»."],
  ["^servidor: (.*)$", "server: $1", "servidor: $1"],
  ["^no puedo conectar con (\\S+) \\(no respondió a tiempo\\)$", "can't connect to $1 (it didn't answer in time)", "não consigo conectar a $1 (não respondeu a tempo)"],
  ["^no puedo conectar con (\\S+) \\(no existe esa dirección\\)$", "can't connect to $1 (that address doesn't exist)", "não consigo conectar a $1 (esse endereço não existe)"],
  ["^no puedo conectar con (\\S+) \\(se cortó la conexión\\)$", "can't connect to $1 (the connection was cut)", "não consigo conectar a $1 (a conexão caiu)"],
  ["^no puedo conectar con (\\S+) \\(nadie escucha en esa dirección\\)$", "can't connect to $1 (nothing is listening at that address)", "não consigo conectar a $1 (ninguém escuta nesse endereço)"],
  ["^no puedo conectar con (\\S+) \\(falló la conexión segura \\(https\\)\\)$", "can't connect to $1 (the secure connection (https) failed)", "não consigo conectar a $1 (a conexão segura (https) falhou)"],
  ["^no puedo conectar con (\\S+) \\((.*)\\)$", "can't connect to $1 ($2)", "não consigo conectar a $1 ($2)"],
  ["^(\\S+) respondió (\\d+)$", "$1 answered $2", "$1 respondeu $2"],
  ["^ERROR: (.*)$", "ERROR: $1", "ERRO: $1"],
  ["^Motor de piezas encendido\\.$", "Piece engine on.", "Motor de peças ligado."],
  ["^Falta libtorrent: instala con «pip install libtorrent»\\.$", "libtorrent is missing: install it with “pip install libtorrent”.", "Falta o libtorrent: instale com «pip install libtorrent»."],
  ["^sin magnet: (.+)$", "no magnet: $1", "sem magnet: $1"],
  ["^en cola$", "queued", "na fila"],
  ["^calculando$", "calculating", "calculando"],
  ["^listo$", "ready", "pronto"],
  ["^No encuentro la carpeta (.+)$", "Can't find the folder $1", "Não encontro a pasta $1"],
  ["^Hay más de ([\\d.,]+) archivos en tus carpetas; muestro los primeros\\.$", "There are more than $1 files in your folders; showing the first ones.", "Há mais de $1 arquivos nas suas pastas; mostro os primeiros."],
  ["^Sin conexión con el catálogo: algunos libros salen sin título\\.$", "No connection to the catalog: some books show without a title.", "Sem conexão com o catálogo: alguns livros aparecem sem título."],
  ["^sin portada$", "no cover", "sem capa"],
  ["^formato no soportado$", "unsupported format", "formato não suportado"],
  ["^no está en el libro$", "not in the book", "não está no livro"],
  ["^ruta desconocida$", "unknown route", "rota desconhecida"],
  ["^no encontrado$", "not found", "não encontrado"],
  ["^trabajo desconocido o caducado$", "unknown or expired job", "trabalho desconhecido ou expirado"],
  ["^petición demasiado grande$", "request too large", "pedido grande demais"],
  ["^el servidor está calculando muchos planes ahora mismo: inténtalo en unos minutos$", "the server is calculating many plans right now: try again in a few minutes", "o servidor está calculando muitos planos agora: tente em alguns minutos"],
  ["^demasiadas peticiones seguidas: espera un momento$", "too many requests in a row: wait a moment", "muitos pedidos seguidos: espere um momento"],
  ["^este servidor pide clave: ponla en Ajustes → Clave del servidor$", "this server needs a key: set it in Settings → Server key", "este servidor pede chave: coloque em Ajustes → Chave do servidor"],
  ["^cada regla debe ser un objeto \\{condición: valor\\}$", "each rule must be an object {condition: value}", "cada regra deve ser um objeto {condição: valor}"],
  ["^md5_archivo no se admite aquí; manda la lista en 'md5'$", "md5_archivo isn't allowed here; send the list in 'md5'", "md5_archivo não é aceito aqui; mande a lista em 'md5'"],
  ["^Condición desconocida en reglas: '(.+)'$", "Unknown condition in rules: '$1'", "Condição desconhecida nas regras: '$1'"],
  ["^Hace falta qBittorrent 4\\.5 o más nuevo \\(tienes (.+)\\)\\.$", "qBittorrent 4.5 or newer is needed (you have $1).", "É preciso qBittorrent 4.5 ou mais novo (você tem $1)."],
  ["^qBittorrent rechazó el usuario/contraseña \\(o bloqueó tu IP por muchos intentos\\)\\.$", "qBittorrent rejected the username/password (or banned your IP after too many attempts).", "O qBittorrent recusou usuário/senha (ou bloqueou seu IP por muitas tentativas)."],
  ["^qBittorrent rechazó el usuario/contraseña\\.$", "qBittorrent rejected the username/password.", "O qBittorrent recusou usuário/senha."],
  ["^qBittorrent pide usuario y contraseña: (.*)$", "qBittorrent asks for a username and password: set them in Settings, or turn on “Bypass authentication for clients on localhost” in qBittorrent.", "O qBittorrent pede usuário e senha: coloque-os em Ajustes, ou ative «Ignorar autenticação para clientes no localhost» no qBittorrent."],
  ["^Seguir el plan$", "Next part of the plan", "Próxima parte do plano"],
  ["^  (.+) · (.+) · (\\d+) seeders$", "  $1 · $2 · $3 seeders", "  $1 · $2 · $3 seeders"],
].map(([p, en, pt]) => [new RegExp(p), {en, pt}]);
// Mensajes que ya llegan en inglés (servidor del catálogo): se traducen a es/pt. [regex, es, pt]
const MSG_EN = [
  [/^too many requests in a row: wait a moment$/, "demasiadas peticiones seguidas: espera un momento", "muitas requisições seguidas: espere um pouco"],
  [/^this server needs a key: set it in Settings → Server key$/, "este servidor pide clave: ponla en Ajustes → Clave del servidor", "este servidor pede chave: coloque em Ajustes → Chave do servidor"],
  [/^no cover$/, "sin portada", "sem capa"],
  [/^not found$/, "no encontrado", "não encontrado"],
  [/^unknown or expired job$/, "trabajo desconocido o caducado", "trabalho desconhecido ou expirado"],
  [/^unknown route$/, "ruta desconocida", "rota desconhecida"],
  [/^request too large$/, "petición demasiado grande", "requisição grande demais"],
  [/^the server is calculating many plans right now: try again in a few minutes$/, "el servidor está calculando muchos planes ahora mismo: inténtalo en unos minutos", "o servidor está calculando muitos planos agora: tente em alguns minutos"],
];
function trMsg(linea) {
  linea = String(linea ?? "");
  if (LANG !== "en") for (const [re, es, pt] of MSG_EN) {
    const m = linea.match(re);
    if (m) return (LANG === "pt" ? pt : es).replace(/\$(\d)/g, (_, i) => trMsg(m[i] || ""));
  }
  if (LANG === "es") return linea;
  const hora = linea.match(/^(\d\d:\d\d )(.*)$/s);  // el registro del motor lleva la hora delante
  if (hora) return hora[1] + trMsg(hora[2]);
  for (const [re, tr] of MSG) {
    const m = linea.match(re);
    if (m && tr[LANG]) return tr[LANG].replace(/\$(\d)/g, (_, i) => trMsg(m[i] || ""));
  }
  return linea;
}
const trLog = l => (l || []).map(trMsg).join("\n");
async function api(ruta, cuerpo) {
  const r = await fetch(ruta, cuerpo === undefined ? {} : {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(cuerpo)});
  const j = await r.json().catch(() => ({error: r.statusText || "?"}));
  if (!r.ok || j.error) throw new Error(trMsg(j.error || r.statusText));
  return j;
}
/* estado vacío amigable: icono, texto (HTML ya escapado) y botones opcionales */
const vacioHtml = (ico, html, botones) => `<div class="vacio"><div class="vacio-ico" aria-hidden="true">${ico}</div><div>${html}</div>${botones ? `<div class="botones">${botones}</div>` : ""}</div>`;
const cargandoHtml = k => `<div class="vacio"><span class="girando" aria-hidden="true"></span>${esc(t(k))}</div>`;
function aviso(s) { const e = $("#toast"); e.textContent = s; e.classList.add("ver"); clearTimeout(e._t); e._t = setTimeout(() => e.classList.remove("ver"), 2800); }

/* ================================================================ navegación */
// Direcciones en inglés (son las mismas para todo el mundo); por dentro las páginas conservan su nombre.
const RUTAS = {search: "buscar", lists: "listas", rules: "reglas", download: "descargar", library: "mis", keeping: "guardo", settings: "ajustes", book: "libro"};
const VIEJAS = Object.fromEntries(Object.entries(RUTAS).map(([a, b]) => [b, a]));
function ir() {
  const h = location.hash.slice(1) || "search";
  const [pag, arg] = h.split("/");
  const nombre = pag.split("?")[0];
  if (VIEJAS[nombre]) { location.replace("#" + VIEJAS[nombre] + h.slice(nombre.length)); return; }  // enlaces viejos
  const p = RUTAS[nombre] || "buscar";
  document.querySelectorAll("main > section").forEach(s => s.classList.add("oculto"));
  ($("#p-" + p) || $("#p-buscar")).classList.remove("oculto");
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("activo", a.dataset.p === p || (p === "libro" && a.dataset.p === "buscar")));
  clearInterval(tSondeo);
  if (p === "libro") verLibro(arg);
  if (p === "buscar" && !ultimaBusqueda) pintarInicio();
  if (p === "listas") pintarListas();
  if (p === "reglas") cargarReglas();
  if (p === "descargar") abrirDescargar();
  if (p === "ajustes") { cargarAjustes(); pintarCuentaAjustes(); }
  if (p === "mis") cargarMis();
  if (p === "guardo") pintarGuardo();
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", ir);

