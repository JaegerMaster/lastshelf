// The Last Shelf · torrent map: the panel of one torrent · SPDX-License-Identifier: AGPL-3.0-or-later
// The catalog names its fields in Spanish: piezas = pieces, bloques = blocks of ~1 GB, quien = who, rangos = ranges,
// progreso = progress (0 to 1), apodo = nickname, de = how many blocks there are.

const BLOCK_SIZE = 2 ** 30;
const MAX_SQUARES = 2500; // with more pieces than this, each square is a group of them

// your own pieces: they come in the # of the app's link and are never sent to the server
const MY_PIECES = (() => {
  const hash = new URLSearchParams(location.hash.slice(1));
  const ranges = (hash.get("mine") || "")
    .split(".")
    .filter(Boolean)
    .map((range) => range.split("-").map(Number))
    .filter(([from]) => !isNaN(from))
    .map(([from, to]) => [from, isNaN(to) ? from : to]);
  return { btih: (hash.get("t") || "").toLowerCase(), ranges };
})();

const nickname = (person) => person.apodo || t("anonymous");
const overlaps = (ranges, first, last) => ranges.some(([from, to]) => from <= last && to >= first);
const keptBy = (names) => (names.length ? t("kept_by", { q: names.join(", ") }) : t("nobody_yet"));

/** A square of the grid. `share` goes from 0 (nobody keeps it) to 1 (all of it is kept). */
function square(share, title, isMine = false) {
  const kind = isMine ? "mine" : share >= 1 ? "kept" : share > 0 ? "partial" : "";
  const label = (isMine ? `★ ${t("your_piece")} · ` : "") + title;
  return `<b class="${kind}" style="--share:${Math.round(share * 100)}%" title="${esc(label)}"></b>`;
}

/** Splits `total` things in at most MAX_SQUARES groups and draws each one with draw(first, last, label). */
function drawSquares(total, kind, draw) {
  const size = Math.ceil(total / MAX_SQUARES);
  const squares = [];
  for (let first = 0; first < total; first += size) {
    const last = Math.min(total, first + size) - 1;
    const label =
      size > 1
        ? t(kind + "s", { a: num(first + 1), b: num(last + 1), n: num(total) })
        : t(kind, { i: num(first + 1), n: num(total) });
    squares.push(draw(first, last, label));
  }
  return { squares, size };
}

/** The exact pieces that people using the app say they keep. */
function squaresFromPieces(pieces, myRanges) {
  const isKept = new Uint8Array(pieces.total);
  for (const person of pieces.quien) for (const [from, to] of person.rangos) isKept.fill(1, from, to + 1);
  return drawSquares(pieces.total, "piece", (first, last, label) => {
    const kept = isKept.subarray(first, last + 1).reduce((a, b) => a + b, 0);
    const names = pieces.quien.filter((person) => overlaps(person.rangos, first, last)).map(nickname);
    const isMine = Boolean(myRanges) && overlaps(myRanges, first, last);
    return square(kept / (last - first + 1), `${label} — ${keptBy([...new Set(names)])}`, isMine);
  });
}

/** Only the ~1 GB blocks are known. */
function squaresFromBlocks(torrent, blockCount) {
  return drawSquares(blockCount, "block", (first, last, label) => {
    const people = [];
    for (let i = first; i <= last; i++) people.push(...(torrent.bloques[i] || []));
    const kept = people.reduce((sum, person) => sum + person.progreso, 0) / (last - first + 1);
    return square(Math.min(1, kept), `${label} — ${keptBy([...new Set(people.map(nickname))])}`);
  });
}

function whoKeepsWhat(torrent, pieces, blockCount) {
  if (pieces.quien.length) {
    return pieces.quien.map((person) => {
      const count = person.rangos.reduce((sum, [from, to]) => sum + to - from + 1, 0);
      const percent = (100 * count) / (pieces.total || 1);
      const p = percent > 0 && percent < 1 ? "<1" : Math.round(percent);
      return `<li>${esc(nickname(person))}: ${esc(t("panel.has", { n: count, p }))}</li>`;
    });
  }
  return Object.entries(torrent.bloques).map(([i, people]) => {
    const names = people.map((person) => `${esc(nickname(person))} (${Math.round(person.progreso * 100)} %)`);
    return `<li>${esc(t("block", { i: Number(i) + 1, n: blockCount }))}: ${names.join(", ")}</li>`;
  });
}

const formatPiece = (bytes) => (bytes >= 2 ** 20 ? bytes / 2 ** 20 + " MB" : bytes / 1024 + " KB");
const squareSize = (count) =>
  count > 1500 ? 8 : count > 700 ? 10 : count > 300 ? 12 : count > 120 ? 16 : count > 40 ? 20 : 26;

/** What we know about any torrent, whether or not someone keeps it with the app. */
function factsView(torrent, bookcase, keptText) {
  const date = /__(\d{4})(\d\d)(\d\d)T/.exec(torrent.ruta);
  const day = date && new Date(+date[1], date[2] - 1, +date[3]);
  const facts = [
    ["fact.collection", bookcase.name],
    ["fact.size", formatBytes(torrent.bytes)],
    day && ["fact.date", day.toLocaleDateString(LANG, { day: "numeric", month: "long", year: "numeric" })],
    ["fact.kept", keptText],
    ["fact.file", torrent.ruta],
  ];
  const row = ([key, value]) => `<div><dt>${esc(t(key))}</dt><dd>${esc(value)}</dd></div>`;
  return `<dl>${facts.filter(Boolean).map(row).join("")}</dl>`;
}

function squaresView(torrent, pieces, myRanges, blockCount) {
  const byPiece = pieces.quien.length > 0;
  const { squares, size } = byPiece
    ? squaresFromPieces(pieces, myRanges)
    : squaresFromBlocks(torrent, blockCount);
  const one = byPiece && torrent.pieza ? torrent.pieza * size : 0;
  const scale = one ? t("square.piece", { p: formatPiece(one) }) : t("square.block", { g: num(size) });
  const legend = [["kept", "square.kept"], ["", "square.free"], myRanges && ["mine", "square.mine"]].filter(
    Boolean,
  );
  return `<h3>${esc(t("squares.title"))}</h3>
    <p class="details">${esc(scale)}</p>
    <div class="blocks" style="--size:${squareSize(squares.length)}px">${squares.join("")}</div>
    <p class="blocks-legend">${legend.map(([kind, key]) => `<span><b class="${kind}"></b>${esc(t(key))}</span>`).join("")}</p>`;
}

function panelView(torrent, index) {
  const cell = MAP.celdas[index];
  const people = torrent.seeders ?? cell[0];
  const level = LEVELS.find((l) => l.matches(people));
  const blockCount = torrent.de || 1;
  const isMine = MY_PIECES.btih && MY_PIECES.btih === torrent.btih && MY_PIECES.ranges.length;
  const myRanges = isMine ? MY_PIECES.ranges : null;
  let pieces = torrent.piezas?.total ? torrent.piezas : { total: 0, quien: [] };
  if (myRanges && !pieces.total && torrent.pieza && torrent.bytes) {
    pieces = {
      total: Math.ceil(torrent.bytes / torrent.pieza),
      quien: [{ apodo: t("you"), rangos: myRanges }],
    };
  }
  const keepers = whoKeepsWhat(torrent, pieces, blockCount);
  const keptText = cell[2] > 0 ? t("covered", { p: cell[2], n: cell[3] }) : t("kept_none");
  const magnet = /^magnet:\?/.test(torrent.magnet || "") ? torrent.magnet : "";
  return `<h2>${esc(shortName(torrent.ruta))}</h2>
    <p class="health"><i style="background:var(${level.color})"></i><span><b>${esc(sharedBy(people))}</b> ${esc(t("health." + level.id))}</span></p>
    ${factsView(torrent, bookcaseOf(index), keepers.length ? keptText : t("kept_none"))}
    ${magnet ? actionsView(torrent, magnet) : ""}
    <div id="peek"><button class="button small" onclick="peekInside('${esc(torrent.btih)}')">${esc(t("peek"))}</button></div>
    ${squaresView(torrent, pieces, myRanges, blockCount)}
    ${keepers.length ? `<h3>${esc(t("panel.who"))}</h3><ul class="list">${keepers.join("")}</ul>` : ""}
    <p class="details">${esc(t("panel.help"))}</p>`;
}

const PEEK_TITLES = 8;
/** Some real titles of a torrent. Only when asked: the list of files can be several MB. */
async function peekInside(btih) {
  const box = $("#peek");
  const say = (key) => (box.innerHTML = `<p class="details" role="status">${esc(t(key))}</p>`);
  say("peek.loading");
  try {
    const books = await loadBooks(btih);
    if (!books.length) return say("peek.none");
    const step = Math.max(1, Math.floor(books.length / PEEK_TITLES));
    const md5s = books.filter((_, i) => i % step === 0).map((book) => book.md5).slice(0, PEEK_TITLES);
    const response = await fetch(API + "/api/identify", { method: "POST", body: JSON.stringify({ claves: md5s }) });
    if (!response.ok) throw new Error(response.status);
    const found = await response.json();
    const titles = md5s.map((md5) => found[md5]).filter((book) => book?.titulo);
    if (!titles.length) return say("peek.none");
    const row = ({ md5, titulo, autor }) =>
      `<li><a href="../search/#b=${esc(md5)}">${esc(titulo)}</a>${autor ? ` <small>${esc(autor)}</small>` : ""}</li>`;
    box.innerHTML = `<h3>${esc(t("peek.title"))}</h3><p class="details">${esc(t("peek.count", { n: num(books.length) }))}</p><ul class="list">${titles.map(row).join("")}</ul>`;
  } catch (_) {
    say("peek.failed");
  }
}

let lastPanel = 0;
/** Opens the torrent number `index` of the map. `loaded` is its data, if we already have it. */
async function openPanel(index, loaded) {
  const thisPanel = ++lastPanel;
  const { books } = bookcaseOf(index);
  const position = books.indexOf(index);
  const show = (content) => {
    const go = (step, label, arrow) =>
      `<button class="button small" ${books[position + step] === undefined ? "disabled" : ""} onclick="openPanel(${books[position + step]})" aria-label="${esc(t(label))}">${arrow}</button>`;
    $("#panel").innerHTML = `<div class="panel-top">
        ${go(-1, "previous", "←")}${go(1, "next", "→")}
        <span>${num(position + 1)} / ${num(books.length)}</span>
        <button class="close" aria-label="${esc(t("close"))}" onclick="closePanel()">${CLOSE_ICON}</button>
      </div>${content}`;
  };
  SELECTED = index;
  const box = WHOLE.flyToBook(index);
  $("#panel").classList.toggle("left", box.left + box.width / 2 > innerWidth / 2);
  $("#panel").style.display = "block";
  show(`<div class="loading">${esc(t("loading_torrent"))}</div>`);
  let content;
  try {
    content = panelView(loaded || (await getJson(API + "/api/c/map/" + index)), index);
  } catch (_) {
    content = `<p class="details">${esc(t("offline"))}</p>`;
  }
  if (thisPanel === lastPanel) show(content); // unless you already opened another one, or closed it
}
function closePanel() {
  lastPanel++;
  $("#panel").style.display = "none";
  SELECTED = -1;
  if (MAP) WHOLE.draw();
}
