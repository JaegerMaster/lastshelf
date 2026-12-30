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
  $("#idioma").value = LANG; $("#idioma-cod").textContent = LANG.toUpperCase(); paintUpdate();
}
let NOMBRES_IDIOMA = null;
function nombreIdioma(c) {
  if (!c || c === "?") return "?";
  try { NOMBRES_IDIOMA = NOMBRES_IDIOMA || new Intl.DisplayNames([LOCALES[LANG]], {type: "language"}); const n = NOMBRES_IDIOMA.of(c); return n && n !== c ? `${n[0].toUpperCase()}${n.slice(1)} [${c}]` : c; }
  catch { return c; }
}
const nombreTipo = c => t("t." + (c || ""));
// icono de cada tipo de contenido (el texto va aparte, en TXT)
const ICO_TIPO = {book_nonfiction: "book", book_fiction: "book", book_unknown: "book", book_comic: "comic", magazine: "news",
  standards_document: "doc", musical_score: "music", journal_article: "flask", audiobook: "audio", other: "dots"};
const icoTipo = c => ico(ICO_TIPO[c] || "help");

/* ================================================================ utilidades */
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
/* icono del sprite: ico("check") o ico("alert", "c-ojo"); nombre y clase son fijos del código, nunca datos */
const ico = (nombre, clase) => `<svg class="i${clase ? " " + clase : ""}" aria-hidden="true"><use href="#i-${nombre}"/></svg>`;
const humano = n => { n = +n || 0; for (const u of ["B","KB","MB","GB","TB","PB"]) { if (n < 1024 || u === "PB") return (u === "B" ? n : n.toFixed(1)) + u; n /= 1024; } };
const miles = n => (+n || 0).toLocaleString(LOCALES[LANG]);
const norm = s => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
let INFO = {local: document.body.hasAttribute("data-app")}, LISTAS = {quiero:{}, no_quiero:{}}, REGLAS = {incluir:[], excluir:[], siempre:[]};
let ultimaBusqueda = null, tSondeo = null, PESTANA = "todo";

/* Mensajes que llegan del programa (siempre en español): se traducen aquí al idioma elegido. */
const MSG = [
  ["^Escribe la ruta completa de la carpeta\\.$", "Write the whole path of the folder.", "Escreva o caminho completo da pasta."],
  ["^No es una dirección: (.+)$", "It is not an address: $1", "Não é um endereço: $1"],
  ["^No puedo leer (.+)$", "Cannot read $1", "Não consigo ler $1"],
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
  ["^Escribe la ruta completa de la carpeta de Calibre\\.$", "Write the full path of the calibre folder.", "Escreva o caminho completo da pasta do Calibre."],
  ["^La carpeta de Calibre no puede ser una donde ya tienes libros: Calibre borra lo que toma de ella\\.$", "The calibre folder can't be one where you already have books: calibre deletes what it takes from it.", "A pasta do Calibre não pode ser uma onde você já tem livros: o Calibre apaga o que pega dela."],
  ["^Esa carpeta ya tiene libros, y Calibre los borraría después de tomarlos\\. Elige una vacía\\.$", "That folder already has books in it, and calibre would delete them after taking them. Choose an empty one.", "Essa pasta já tem livros, e o Calibre os apagaria depois de pegá-los. Escolha uma vazia."],
  ["^Esa es la biblioteca de Calibre\\. Elige una carpeta aparte y vacía: Calibre toma los libros de ahí\\.$", "That is calibre's own library. Choose a separate, empty folder: calibre takes the books from there.", "Essa é a própria biblioteca do Calibre. Escolha uma pasta separada e vazia: o Calibre pega os livros de lá."],
  ["^Calibre no acepta carpetas cuyo nombre empieza con un punto o un guion bajo\\. Elige otra\\.$", "calibre doesn't accept folders whose name starts with a dot or an underscore. Choose another one.", "O Calibre não aceita pastas cujo nome começa com ponto ou sublinhado. Escolha outra."],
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
  ["^Listos: ([\\d.,]+)\\. Sin lista de archivos todavía: ([\\d.,]+) \\(quedan parados; sus libros se eligen solos cuando llegue\\)\\.$", "Ready: $1. Still without a file list: $2 (left paused; their books are chosen by themselves when it comes).", "Prontos: $1. Ainda sem lista de arquivos: $2 (ficam parados; seus livros são escolhidos sozinhos quando ela chegar)."],
  ["^(.+): ya no quieres ([0-9a-f]{32}), así que dejo de bajarlo\\.$", "$1: you no longer want $2, so it stops.", "$1: você não quer mais $2, então ele para."],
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
  [/^  ! (.+): qBittorrent did not let us choose its files \(error (\d+)\), so it was stopped\.$/, "  ! $1: qBittorrent no dejó elegir sus archivos (error $2), así que quedó detenido.", "  ! $1: o qBittorrent não deixou escolher os arquivos (erro $2), então ficou parado."],
  [/^Can't find the folder (.+)$/, "No encuentro la carpeta $1", "Não encontro a pasta $1"],
  [/^There are more than ([\d.,]+) files in your folders; showing the first ones\.$/, "Hay más de $1 archivos en tus carpetas; muestro los primeros.", "Há mais de $1 arquivos nas suas pastas; mostro os primeiros."],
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
let CHANGES = 0;  // goes up when something is changed from this page: an answer asked for before that is already old
async function api(ruta, cuerpo) {
  if (cuerpo === undefined) return call(ruta);
  CHANGES++;
  try { return await call(ruta, cuerpo); } finally { CHANGES++; }
}
/* «Want» and «Don't want»: the page changes right away and the app is told afterwards, one change at a time */
let SENDING = 0, listQueue = Promise.resolve();
function setList(md5, list, on, desc = "") {
  const next = {quiero: {...LISTAS.quiero}, no_quiero: {...LISTAS.no_quiero}}, turn = setList.last = (setList.last || 0) + 1;
  delete next.quiero[md5]; delete next.no_quiero[md5];
  if (on) next[list][md5] = desc;
  LISTAS = next; SENDING++; CHANGES++;
  const sent = listQueue.then(() => api("/api/lists", {md5, lista: list, accion: on ? "poner" : "quitar", desc}));
  listQueue = sent.catch(() => {});
  return sent.then(saved => { tellTabs(); if (turn === setList.last) LISTAS = saved; return saved; },
    async e => { LISTAS = await api("/api/lists").catch(() => LISTAS); throw e; }).finally(() => { SENDING--; CHANGES++; });
}
/** Several books at once to «Want», after the changes that are still on their way. */
async function wantAll(md5s, titles) {
  const sent = listQueue.then(() => api("/api/lists", {md5s, titles}));
  listQueue = sent.catch(() => {});
  LISTAS = await sent; tellTabs();
}
/** The page stays in the browser when the app is closed: it says so, instead of going on as if something was moving. */
function appAnswers(yes) {
  appAnswers.failed = yes ? 0 : (appAnswers.failed || 0) + 1;
  $("#closed-bar").classList.toggle("oculto", appAnswers.failed < 2 || $("#update-go").disabled);  // while it updates, it is expected
}
async function call(ruta, cuerpo, signal) {
  let r;
  try { r = await fetch(ruta, cuerpo === undefined ? {signal} : {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(cuerpo)}); }
  catch (e) { if (e.name === "AbortError") throw e; appAnswers(false); throw new Error(t("closed.e")); }
  appAnswers(true);
  const j = await r.json().catch(() => ({error: r.statusText || "?"}));
  if (!r.ok || j.error) throw new Error(trMsg(j.error || r.statusText));
  return limpiarMd5(j);
}
/* The list of My books. It can have 50,000: every page shares one copy, and it only travels when it has changed. */
let LIB = null;
async function getLibrary(fresh) {
  const r = await api("/api/library?" + (fresh ? "fresh=1&" : "") + (LIB ? "v=" + LIB.v : ""));
  return LIB = r.same && LIB ? {...LIB, ...r} : r;
}
/* Los md5 llegan del catálogo y van a enlaces y atributos (#book/<md5>, data-md5): si uno no es
   un md5 de verdad (32 hex) se quita, para que nunca pueda colarse HTML por ahí. */
const ES_MD5 = /^[0-9a-f]{32}$/;
function limpiarMd5(o) {
  if (Array.isArray(o)) { o.forEach(limpiarMd5); return o; }
  if (o && typeof o === "object") for (const k in o) {
    const v = o[k];
    if (k === "md5" || k === "md5_calc") {  // de cualquier tipo: un md5 válido en minúsculas o ""
      const m = typeof v === "string" ? v.toLowerCase() : ""; o[k] = ES_MD5.test(m) ? m : "";
    }
    else if (k === "identifiers_unified" && v && typeof v === "object" && !Array.isArray(v)) {
      // aquí el md5 es una lista (solo se muestra filtrada): se queda como lista de md5 válidos
      if ("md5" in v) v.md5 = (Array.isArray(v.md5) ? v.md5 : [v.md5]).map(m => String(m).toLowerCase()).filter(m => ES_MD5.test(m));
      for (const j in v) if (j !== "md5" && v[j] && typeof v[j] === "object") limpiarMd5(v[j]);
    }
    else if (MAPAS_MD5.has(k) && v && typeof v === "object" && !Array.isArray(v)) o[k] = soloMd5(v);
    else if (k === "libros_md5" && Array.isArray(v)) o[k] = v.map(m => String(m).toLowerCase()).filter(m => ES_MD5.test(m));
    else if (v && typeof v === "object") limpiarMd5(v);
  }
  return o;
}
// listas {quiero, no_quiero} y plan.libros van con el md5 como clave
const MAPAS_MD5 = new Set(["quiero", "no_quiero", "libros"]);
const soloMd5 = o => { const r = {}; for (const [k, v] of Object.entries(o)) { const m = k.toLowerCase(); if (ES_MD5.test(m)) r[m] = v && typeof v === "object" ? limpiarMd5(v) : v; } return r; };
/* estado vacío amigable: nombre de icono, texto (HTML ya escapado) y botones opcionales */
const vacioHtml = (icono, html, botones) => `<div class="vacio"><div class="vacio-ico" aria-hidden="true">${ico(icono)}</div><div>${html}</div>${botones ? `<div class="botones">${botones}</div>` : ""}</div>`;
const cargandoHtml = k => `<div class="vacio"><span class="girando" aria-hidden="true"></span>${esc(t(k))}</div>`;
function aviso(s) { const e = $("#toast"); e.textContent = s; e.classList.add("ver"); clearTimeout(e._t); e._t = setTimeout(() => e.classList.remove("ver"), 2800); }

/* ================================================================ kit
   Piezas comunes de la interfaz (ver ../final/KIT.md):
   ico(nombre, clase?)                         icono del sprite
   estado(tipo, texto)                         etiqueta de estado: icono + texto (ok | baja | ojo | mal | gris)
   tam(a, b) · vel(b, s)                       «452 MB / 1 GB · 44%» · «↓ 35 KB/s · ↑ 20 KB/s» (números con .num)
   cabSeccion({id, icono, titulo, resumen, controles})   cabecera plegable de <section class="sec">
   tablaOrdenable({id, cols, filas, clave, porDefecto, limite})   tabla con orden por columnas y «Ver todos»
   aviso2(tipo, titulo, texto, acciones)       llamada: idle | todo | ready | warn (no es el toast aviso())
   confirmar(texto) · pedir(texto, valor)     diálogos propios en vez de confirm()/prompt()
   ================================================================ */
const ESTADO_ICO = {ok: "check", baja: "down", ojo: "alert", mal: "alert", gris: "clock"};
// el color solo dice el estado: verde = lo tienes o compartes, azul = bajando, ámbar = mirar, rojo = falló
const COLLECTION_NAMES = {lgli: "Libgen.li", lgrs: "Libgen.rs", zlib: "Z-Library", zlibzh: "Z-Library (Chinese)", scihub: "Sci-Hub", ia: "Internet Archive",
  hathi: "HathiTrust", duxiu: "DuXiu", nexusstc: "Nexus/STC", upload: "Community uploads", magzdb: "MagzDB"};  // the same ones as in sitio/search/index.js
const collectionName = c => COLLECTION_NAMES[c] || c;
const estado = (tipo, texto) => `<span class="st st-${tipo}">${ico(ESTADO_ICO[tipo] || "clock")}${esc(texto)}</span>`;
const pctDe = (a, b) => b ? Math.min(100, Math.round(100 * a / b)) : 0;
const humanoE = n => humano(n).replace(/\.0(?=[A-Z])/, "").replace(/([\d.])([A-Z])/, "$1 $2");  // «452 MB», «1 GB»
const tam = (a, b) => `<span class="num">${humanoE(a)} / ${humanoE(b)} · ${pctDe(a, b)}%</span>`;
const velN = b => { const k = (+b || 0) / 1024; return k && k < 1 ? "<1" : miles(Math.round(k)); };
const vel = (b, s) => `<span class="num"><span class="c-baja">↓ ${esc(velN(b))}</span> KB/s · <span class="c-ok">↑ ${esc(velN(s))}</span> KB/s</span>`;

/* Secciones plegables: la cabecera (chevron, icono, h2, resumen gris, controles) recuerda si está plegada */
// guardado: "1" plegada, "0" abierta; sin elegir: PLEGADAS_DEF dice (p. ej. secciones que aún no interesan)
const PLEGADAS_DEF = new Set();
const plegada = id => { let v = null; try { v = localStorage.getItem("sec_" + id); } catch (_) {} return v === "1" || (v !== "0" && PLEGADAS_DEF.has(id)); };
function cabSeccion({id, icono, titulo, resumen, controles}) {
  const cerrada = plegada(id);
  return `<div class="sec-cab"><h2><button type="button" class="sec-boton" data-sec-plegar="${esc(id)}" aria-expanded="${!cerrada}">${ico("chev", "chev")}${icono ? ico(icono) : ""}${esc(titulo)}</button></h2>${resumen ? `<span class="sec-resumen">${resumen}</span>` : ""}${controles ? `<div class="sec-ctl">${controles}</div>` : ""}</div>`;
}
// tras pintar la sección: section.sec con data-sec y la cabecera dentro
const aplicarPlegado = sec => sec && sec.classList.toggle("plegada", plegada(sec.dataset.sec));
document.addEventListener("click", e => {
  const b = e.target.closest("[data-sec-plegar]"); if (!b) return;
  const id = b.dataset.secPlegar, sec = b.closest(".sec"), cerrar = !plegada(id);
  try { localStorage.setItem("sec_" + id, cerrar ? "1" : "0"); } catch (_) {}
  b.setAttribute("aria-expanded", !cerrar); if (sec) sec.classList.toggle("plegada", cerrar);
});

// a link to a section of a page: it is opened if it was folded, and brought into view
document.addEventListener("click", e => {
  const a = e.target.closest("[data-open-sec]"); if (!a) return;
  const id = a.dataset.openSec;
  try { localStorage.setItem("sec_" + id, "0"); } catch (_) {}
  for (const wait of [150, 900]) setTimeout(() => {  // again when the sections above have been painted
    const sec = document.querySelector(`[data-sec="${id}"]`); if (!sec || !sec.offsetParent) return;
    aplicarPlegado(sec); sec.querySelector("[data-sec-plegar]")?.setAttribute("aria-expanded", "true"); sec.scrollIntoView({block: "start"});
  }, wait);
});

/* Cabeceras del kit en secciones fijas del HTML: <section class="sec" data-sec="id" data-cab="icono:clave">.
   resumenes y controles: {id: html ya escapado}. Se puede llamar otra vez (cambio de idioma, datos nuevos). */
function cabsFijas(raiz, resumenes = {}, controles = {}) {
  raiz.querySelectorAll("section.sec[data-cab]").forEach(s => {
    const [icono, clave] = s.dataset.cab.split(":"), id = s.dataset.sec;
    ponerCab(s, {id, icono, titulo: t(clave), resumen: resumenes[id], controles: controles[id]});
  });
}
/* pone (o cambia) la cabecera del kit al principio de la sección y le aplica el plegado guardado */
function ponerCab(sec, op) {
  const html = cabSeccion(op), vieja = sec.querySelector(":scope > .sec-cab");
  if (vieja) vieja.outerHTML = html; else sec.insertAdjacentHTML("afterbegin", html);
  aplicarPlegado(sec);
}

/* Tablas ordenables. cols: [{k, titulo, orden?: fila => valor, num?, clase?, html: fila => celda}].
   Pinta en el elemento #id; cada tabla guarda su orden y si se ven todas las filas. */
const TABLAS = {};
/* El orden activo de una tabla (columna elegida o el de por defecto), para ordenar igual filas que van dentro
   de otra (p. ej. los bloques de un grupo). cols opcional: columnas para esas filas, con las mismas claves. */
function ordenDe(id, cols) {
  const st = TABLAS[id] || {}, col = (cols || st.cols || []).find(c => c.k === st.k && c.orden);
  return col ? (a, b) => { const x = col.orden(a), y = col.orden(b); return (x < y ? -1 : x > y ? 1 : 0) * st.dir; } : null;
}
function tablaOrdenable({id, cols, filas, clave, porDefecto, hijas, limite = 0, nombre = ""}) {
  const st = TABLAS[id] = TABLAS[id] || {k: null, dir: 1, todas: false};
  Object.assign(st, {cols, filas, clave, porDefecto, hijas, limite, nombre});
  const col = cols.find(c => c.k === st.k && c.orden);
  let xs = [...filas];
  const cmp = ordenDe(id) || porDefecto; if (cmp) xs.sort(cmp);
  const total = xs.length, corta = limite && total > limite && !st.todas;
  if (corta) xs = xs.slice(0, limite);
  const th = c => { const on = col && c.k === col.k, cls = [c.num ? "num" : "", c.clase || ""].filter(Boolean).join(" ");
    if (!c.orden) return `<th${cls ? ` class="${cls}"` : ""}>${esc(c.titulo || "")}</th>`;
    return `<th class="${cls}" aria-sort="${on ? (st.dir > 0 ? "ascending" : "descending") : "none"}"><button type="button" class="t-orden${on ? " on" : ""}" data-t-orden="${esc(c.k)}">${esc(c.titulo)}${ico(on && st.dir < 0 ? "sdown" : "sup", "caret")}</button></th>`; };
  // en pantallas estrechas cada fila se apila: la primera columna con título arriba y el resto con su nombre (data-l)
  const pri = (cols.find(c => c.titulo) || {}).k;
  const td = (c, f) => { const cls = [c.num ? "num" : "", c.clase || "", c.k === pri ? "t-pri" : "", c.titulo ? "" : "t-sin"].filter(Boolean).join(" ");
    return `<td${cls ? ` class="${cls}"` : ""}${c.titulo && c.k !== pri ? ` data-l="${esc(c.titulo)}"` : ""}>${c.html(f)}</td>`; };
  const mas = limite && total > limite ? `<tr class="t-mas"><td colspan="${cols.length}"><button type="button" data-t-mas>${esc(st.todas ? t("kit.menos") : t("kit.todos", {n: miles(total), c: nombre}).trim())}</button></td></tr>` : "";
  const nota = col ? `<div class="t-nota">${esc(t("kit.orden", {c: col.titulo}))} · <button type="button" class="enlace" data-t-defecto>${esc(t("kit.defecto"))}</button></div>` : "";
  const ords = cols.filter(c => c.orden);
  const movil = ords.length ? `<div class="t-orden-m"><label>${esc(t("kit.ordenar"))} <select data-t-sel>${[`<option value="">${esc(t("kit.normal"))}</option>`, ...ords.map(c => `<option value="${esc(c.k)}"${col && c.k === col.k ? " selected" : ""}>${esc(c.titulo)}</option>`)].join("")}</select></label>${col ? `<button type="button" class="ib" data-t-dir aria-label="${esc(t(st.dir > 0 ? "kit.asc" : "kit.desc"))}" title="${esc(t(st.dir > 0 ? "kit.asc" : "kit.desc"))}">${ico(st.dir < 0 ? "sdown" : "sup")}</button>` : ""}</div>` : "";
  const fila = (f, hija = false) => `<tr${hija ? ' class="t-hija"' : clave ? ` data-clave="${esc(clave(f))}"` : ""}>${cols.map(c => td(c, f)).join("")}</tr>`;
  const cuerpo = xs.map(f => fila(f) + (hijas ? hijas(f).map(h => fila(h, true)).join("") : "")).join("");
  const el = document.getElementById(id); if (!el) return;
  el.innerHTML = `${movil}<div class="t-marco"><table class="t-kit"><thead><tr>${cols.map(th).join("")}</tr></thead><tbody>${cuerpo}${mas}</tbody></table></div>${nota}`;
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-t-orden],[data-t-mas],[data-t-defecto],[data-t-dir]"); if (!b) return;
  const caja = b.closest("[id]"), st = caja && TABLAS[caja.id]; if (!st) return;
  if (b.hasAttribute("data-t-dir")) st.dir = -st.dir;
  else if (b.dataset.tOrden) { const k = b.dataset.tOrden; st.dir = st.k === k ? -st.dir : 1; st.k = k; }
  else if (b.hasAttribute("data-t-mas")) st.todas = !st.todas;
  else { st.k = null; st.dir = 1; }
  tablaOrdenable({id: caja.id, ...st});
  const otra = document.querySelector(`#${CSS.escape(caja.id)} ${b.hasAttribute("data-t-dir") ? "[data-t-dir]" : `[data-t-orden="${CSS.escape(b.dataset.tOrden || "")}"]`}`); if (otra) otra.focus({preventScroll: true});
});
document.addEventListener("change", e => {
  const s = e.target.closest("[data-t-sel]"); if (!s) return;
  const caja = s.closest("[id]"), st = caja && TABLAS[caja.id]; if (!st) return;
  st.k = s.value || null; st.dir = 1;
  tablaOrdenable({id: caja.id, ...st});
  const otra = document.querySelector(`#${CSS.escape(caja.id)} [data-t-sel]`); if (otra) otra.focus({preventScroll: true});
});

/* Llamada: mensaje a la izquierda y como mucho una acción principal a la derecha. titulo y texto se escapan; acciones es HTML del código.
   op.icono: otro icono del sprite, o "girando" para la ruedita; op.html: texto ya es HTML (hecho con esc()). */
const ICO_LLAMADA = {idle: "check", todo: "plus", ready: "check", warn: "alert"};
const aviso2 = (tipo, titulo, texto, acciones, op = {}) => {
  const i = op.icono === "girando" ? `<span class="girando" aria-hidden="true"></span>` : ico(op.icono || ICO_LLAMADA[tipo] || "check");
  return `<div class="llamada ll-${tipo}" role="status"><div class="ll-msg">${i}<div>${titulo ? `<b>${esc(titulo)}</b>` : ""}${texto ? `<span class="gris">${op.html ? texto : esc(texto)}</span>` : ""}</div></div>${acciones ? `<div class="ll-acc">${acciones}</div>` : ""}</div>`;
};

/* ================================================================ navegación */
// Direcciones en inglés (son las mismas para todo el mundo); por dentro las páginas conservan su nombre.
const RUTAS = {search: "buscar", rules: "reglas", download: "descargar", library: "mis", keeping: "guardo", settings: "ajustes", book: "libro"};
const VIEJAS = Object.fromEntries(Object.entries(RUTAS).map(([a, b]) => [b, a]));
function ir() {
  const h = location.hash.slice(1) || "search";
  const [pag, arg] = h.split("/");
  const nombre = pag.split("?")[0];
  if (nombre === "lists" || nombre === "listas") { location.replace("#download"); return; }  // «Mis listas» vive ahora en Descargas
  if (VIEJAS[nombre]) { location.replace("#" + VIEJAS[nombre] + h.slice(nombre.length)); return; }  // enlaces viejos
  if (nombre === "get") { receiveBooks(arg); return; }  // a link from the website
  const p = RUTAS[nombre] || "buscar", before = ir.page;
  ir.times = (ir.times || 0) + 1;
  if (before === "buscar") ir.results = {y: scrollY, search: SEARCHES};  // to come back to the same place
  if (before && before !== p && unsaved(before)) aviso(t("unsaved.left"));
  ir.page = p;
  document.querySelectorAll("main > section").forEach(s => s.classList.add("oculto"));
  ($("#p-" + p) || $("#p-buscar")).classList.remove("oculto");
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("activo", a.dataset.p === p || (p === "libro" && a.dataset.p === "buscar")));
  { const n = $("#nav"), a = n.querySelector("a.activo");  // en el móvil el menú se desliza: que se vea la página en la que estás
    if (a && n.scrollWidth > n.clientWidth) n.scrollTo({left: Math.max(0, a.offsetLeft - n.offsetLeft - (n.clientWidth - a.offsetWidth) / 2)}); }
  clearInterval(tSondeo);
  if (p === "libro") verLibro(arg);
  if (p === "buscar" && !SEARCHES && !searchAgain()) pintarInicio();
  if (p === "reglas") cargarReglas();
  if (p === "descargar") abrirDescargar();
  if (p === "ajustes") { cargarAjustes(); pintarCuentaAjustes(); }
  if (p === "mis") cargarMis();
  if (p === "guardo") pintarGuardo();
  window.scrollTo(0, p === "buscar" && before !== p && ir.results?.search === SEARCHES ? ir.results.y : 0);
}
history.scrollRestoration = "manual";
window.addEventListener("hashchange", ir);
/** Rules or Settings that you changed and did not save. They stay in the form until you save, discard or close the page. */
const unsaved = p => p === "reglas" ? rulesChanged() : p === "ajustes" && $("#aj-barra").classList.contains("sucia");
addEventListener("beforeunload", e => { if (unsaved("reglas") || unsaved("ajustes")) e.preventDefault(); });
// another tab changed your lists
const tellTabs = () => localStorage.setItem("lists", Date.now() + "." + Math.random());
addEventListener("storage", async e => {
  if (e.key !== "lists" || SENDING) return;
  LISTAS = await api("/api/lists").catch(() => LISTAS); repintarBotones(); if (enDescargas()) refrescarD(false);
});

/* Ventana propia en vez de la del navegador (que se puede bloquear sin que te enteres) */
function ventana(html, alCerrar) {
  const v = document.createElement("div"); v.className = "modal"; v.setAttribute("role", "dialog"); v.setAttribute("aria-modal", "true");
  v.innerHTML = `<div class="modal-caja">${html}</div>`;
  const tecla = e => { if (e.key === "Escape") v.cerrar(); }, antes = document.activeElement;
  v.cerrar = () => { v.remove(); document.removeEventListener("keydown", tecla); window.removeEventListener("hashchange", v.cerrar); if (antes && antes.isConnected) antes.focus(); if (alCerrar) { alCerrar(); alCerrar = null; } };
  v.addEventListener("click", e => { if (e.target === v || e.target.closest("[data-cerrar]")) v.cerrar(); });
  document.addEventListener("keydown", tecla); window.addEventListener("hashchange", v.cerrar);
  document.body.appendChild(v); const f = v.querySelector(".btn.pri") || v.querySelector(".btn"); if (f) f.focus();
  return v;
}
/* confirm() propio: promesa con true (Aceptar) o false (Cancelar, Esc, clic fuera). texto es texto plano. */
function confirmar(texto) {
  return new Promise(ok => {
    let si = false;
    const v = ventana(`<p class="dialogo-texto">${esc(texto)}</p>
      <div class="modal-pie"><button class="btn" type="button" data-cerrar>${esc(t("kit.cancelar"))}</button><button class="btn pri" type="button" data-si>${esc(t("kit.aceptar"))}</button></div>`, () => ok(si));
    v.querySelector("[data-si]").onclick = () => { si = true; v.cerrar(); };
  });
}
/* prompt() propio: promesa con el texto escrito, o null si se cancela */
function pedir(texto, valor = "") {
  return new Promise(ok => {
    let r = null;
    const largo = String(valor).length > 60 || /\n/.test(valor);
    const v = ventana(`<form data-pedir><label class="dialogo-texto" style="display:block" for="pedir-campo">${esc(texto)}</label>
      ${largo ? `<textarea id="pedir-campo" rows="6" style="width:100%;font:inherit;padding:8px 10px;border-radius:8px;border:1px solid var(--campo-borde);background:var(--campo);color:inherit;resize:vertical"></textarea>` : `<input type="text" id="pedir-campo" autocomplete="off">`}
      <div class="modal-pie" style="margin-top:14px"><button class="btn" type="button" data-cerrar>${esc(t("kit.cancelar"))}</button><button class="btn pri" type="submit">${esc(t("kit.aceptar"))}</button></div></form>`, () => ok(r));
    const campo = v.querySelector("#pedir-campo"); campo.value = valor; campo.focus();
    v.querySelector("[data-pedir]").onsubmit = e => { e.preventDefault(); r = campo.value; v.cerrar(); };
  });
}
