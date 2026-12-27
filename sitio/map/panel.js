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

/** Splits the pieces in at most MAX_SQUARES groups and draws each one with draw(first, last, label). */
function pieceSquares(total, draw) {
  const size = Math.ceil(total / MAX_SQUARES);
  const squares = [];
  for (let first = 0; first < total; first += size) {
    const last = Math.min(total, first + size) - 1;
    const label =
      size > 1
        ? t("panel.pieces", { a: first + 1, b: last + 1, n: total })
        : t("panel.piece", { i: first + 1, n: total });
    squares.push(draw(first, last, label));
  }
  return { squares, note: size > 1 ? t("panel.grouped", { g: size }) : "" };
}

/** The exact pieces that people using the app say they keep. */
function squaresFromPieces(pieces, myRanges) {
  const isKept = new Uint8Array(pieces.total);
  for (const person of pieces.quien) for (const [from, to] of person.rangos) isKept.fill(1, from, to + 1);
  return pieceSquares(pieces.total, (first, last, label) => {
    const kept = isKept.subarray(first, last + 1).reduce((a, b) => a + b, 0);
    const names = pieces.quien.filter((person) => overlaps(person.rangos, first, last)).map(nickname);
    const isMine = Boolean(myRanges) && overlaps(myRanges, first, last);
    return square(kept / (last - first + 1), `${label} — ${keptBy([...new Set(names)])}`, isMine);
  });
}

/** Only the ~1 GB blocks are known: each piece takes the state of its block, or each block is a square. */
function squaresFromBlocks(torrent, blockCount) {
  const block = (i) => {
    const people = torrent.bloques[i] || [];
    return {
      share: Math.max(0, ...people.map((person) => person.progreso)),
      label: t("panel.block", { i: i + 1, n: blockCount }),
      who: keptBy(people.map(nickname)),
    };
  };
  if (torrent.pieza && torrent.bytes) {
    return pieceSquares(Math.ceil(torrent.bytes / torrent.pieza), (first, last, label) => {
      const b = block(Math.min(blockCount - 1, Math.floor((first * torrent.pieza) / BLOCK_SIZE)));
      return square(b.share, `${label} · ${b.label} — ${b.who}`);
    });
  }
  const squares = Array.from({ length: blockCount }, (_, i) => {
    const b = block(i);
    const size = torrent.tam_bloques?.[i];
    return square(b.share, `${b.label}${size ? " · " + formatBytes(size) : ""} — ${b.who}`);
  });
  return { squares, note: t("panel.no_piece_size") };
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
    return `<li>${esc(t("panel.block", { i: Number(i) + 1, n: blockCount }))}: ${names.join(", ")}</li>`;
  });
}

const pieceSize = (bytes) => (bytes >= 2 ** 20 ? bytes / 2 ** 20 + " MB" : bytes / 1024 + " KB");
const squareSize = (count) =>
  count > 1500 ? 8 : count > 700 ? 10 : count > 300 ? 12 : count > 120 ? 16 : count > 40 ? 20 : 26;

function panelView(torrent) {
  const blockCount = torrent.de || 1;
  const myRanges =
    MY_PIECES.btih && MY_PIECES.btih === torrent.btih && MY_PIECES.ranges.length ? MY_PIECES.ranges : null;
  let pieces = torrent.piezas?.total ? torrent.piezas : { total: 0, quien: [] };
  if (myRanges && !pieces.total && torrent.pieza && torrent.bytes) {
    pieces = {
      total: Math.ceil(torrent.bytes / torrent.pieza),
      quien: [{ apodo: t("you"), rangos: myRanges }],
    };
  }
  const people = whoKeepsWhat(torrent, pieces, blockCount);
  const paragraph = (text, className = "details") => `<p class="${className}">${esc(text)}</p>`;

  let kept = paragraph(t("panel.nobody"), "list");
  if (people.length) {
    const { squares, note } =
      pieces.total && pieces.quien.length
        ? squaresFromPieces(pieces, myRanges)
        : squaresFromBlocks(torrent, blockCount);
    const piecesPerBlock = Math.max(1, Math.round(BLOCK_SIZE / torrent.pieza));
    kept = `
      ${torrent.pieza ? paragraph(t("panel.each_square", { p: pieceSize(torrent.pieza), n: piecesPerBlock })) : ""}
      ${paragraph(t("panel.colours"))}
      ${note ? paragraph(note) : ""}
      ${myRanges ? paragraph(t("panel.yours"), "details yours") : ""}
      <div class="blocks" style="--size:${squareSize(squares.length)}px">${squares.join("")}</div>
      <h3>${esc(t("panel.who"))}</h3>
      <ul class="list">${people.join("")}</ul>`;
  }
  const summary = { s: torrent.seeders ?? "?", b: formatBytes(torrent.bytes), n: blockCount };
  return `<h2 title="${esc(torrent.ruta)}">${esc(shortName(torrent.ruta))}</h2>
    ${paragraph(t("panel.summary", summary))}
    ${kept}
    ${paragraph(t("panel.help"))}`;
}

let lastPanel = 0;
/** Opens the torrent number `index` of the map. `loaded` is its data, if we already have it. */
async function openPanel(index, loaded) {
  const thisPanel = ++lastPanel;
  const show = (content) => {
    $("#panel").innerHTML =
      `<button class="close" aria-label="Close" onclick="closePanel()">${CLOSE_ICON}</button>${content}`;
  };
  SELECTED = index;
  drawMap();
  $("#panel").style.display = "block";
  show(`<div class="loading">${esc(t("loading"))}</div>`);
  let content;
  try {
    content = panelView(loaded || (await (await fetch(API + "/api/c/map/" + index)).json()));
  } catch (_) {
    content = `<p class="details">${esc(t("offline"))}</p>`;
  }
  if (thisPanel === lastPanel) show(content); // unless you already opened another one, or closed it
}
function closePanel() {
  lastPanel++;
  $("#panel").style.display = "none";
  SELECTED = -1;
  drawMap();
}
