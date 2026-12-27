// The Last Shelf · search: the other books you save along with one · SPDX-License-Identifier: AGPL-3.0-or-later
// Half of the extra space goes to books of the same torrent and half to books of a torrent that one person shares.

const APP_LINK = "http://127.0.0.1:8765/#get/"; // the app on this computer: it asks before adding anything
const MULTIPLES = [0, 2, 5, 10, 20, 50];
const MAX_EXTRAS = 500; // the app takes one more: your book
const RARE_TRIES = 6; // the catalog does not have the list of files of every rare torrent

/** How many bytes of other books come with a book: at least 50 MB with ×5, and never more than 1 GB. */
const extraSpace = (bookBytes, multiple) => Math.min(1e9, multiple * Math.max(1e7, +bookBytes || 0));

/** Reads the "info" part of a torrent. In `text`, each character is a byte. */
function readBencode(text) {
  let at = 0;
  const read = () => {
    const kind = text[at];
    if (kind === "i") {
      const end = text.indexOf("e", at);
      const number = Number(text.slice(at + 1, end));
      at = end + 1;
      return number;
    }
    if (kind === "l" || kind === "d") {
      const items = [];
      for (at++; text[at] !== "e"; ) items.push(read());
      at++;
      if (kind === "l") return items;
      return Object.fromEntries(items.flatMap((key, i) => (i % 2 ? [] : [[key, items[i + 1]]])));
    }
    const colon = text.indexOf(":", at);
    const size = colon < 0 ? NaN : parseInt(text.slice(at, colon), 10);
    if (!(size >= 0)) throw new Error("this is not a torrent");
    at = colon + 1 + size;
    return text.slice(colon + 1, at);
  };
  return read();
}

/** The books of a torrent: only the files with the md5 in their name, which is how the app asks for them. */
function booksOf(info) {
  return (info.files || []).flatMap((file) => {
    const md5 = /(?:^|[^0-9a-f])([0-9a-f]{32})(?![0-9a-f])/i.exec(file.path.at(-1));
    return md5 && file.length > 0 ? [{ md5: md5[1].toLowerCase(), bytes: file.length }] : [];
  });
}

/** The books that fit in `space`, from the position `start` on, as neighbours often share pieces. */
function fillSpace(books, start, space, taken) {
  const chosen = [];
  for (let i = 0; i < books.length && taken.size <= MAX_EXTRAS; i++) {
    const book = books[(start + i) % books.length];
    if (book.bytes > space || taken.has(book.md5)) continue;
    taken.add(book.md5);
    chosen.push(book);
    space -= book.bytes;
  }
  return chosen;
}

/** `own` and `rare` are {books, start}. What one of them can't fill goes to the other. */
function chooseExtras(md5, own, rare, space) {
  const size = (books) => books.reduce((sum, book) => sum + book.bytes, 0);
  const taken = new Set([md5]);
  const chosen = fillSpace(own.books, own.start, space / 2, taken);
  chosen.push(...fillSpace(rare.books, rare.start, space - size(chosen), taken));
  chosen.push(...fillSpace(own.books, own.start, space - size(chosen), taken));
  return chosen;
}

async function loadBooks(btih) {
  const response = await fetch(`${API}/api/torrent-info?btih=${encodeURIComponent(btih)}`);
  if (!response.ok) return [];
  return booksOf(readBencode(new TextDecoder("latin1").decode(await response.arrayBuffer())));
}

let rareBooks = null;
/** The books of a random torrent that only one person shares. Looked up once per visit. */
function loadRareBooks() {
  return (rareBooks ||= (async () => {
    const map = await request("/api/c/map");
    const rare = map.grupos
      .filter(([collection]) => collection.startsWith("external/libgen"))
      .flatMap(([, first, count]) => Array.from({ length: count }, (_, i) => first + i))
      .filter((index) => map.celdas[index][0] === 1);
    for (let i = 0; i < RARE_TRIES && rare.length; i++) {
      const [index] = rare.splice(Math.floor(Math.random() * rare.length), 1);
      const torrent = await request("/api/c/map/" + index);
      const books = await loadBooks(torrent.btih).catch(() => []);
      if (books.length) return books;
    }
    return [];
  })().catch(() => []));
}
