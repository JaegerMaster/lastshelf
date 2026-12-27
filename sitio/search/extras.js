// The Last Shelf · search: the other books you save along with one · SPDX-License-Identifier: AGPL-3.0-or-later
// Half of the extra space goes to books of the same torrent and half to books of a torrent that one person shares.

const APP_LINK = "http://127.0.0.1:8765/#get/"; // the app on this computer: it asks before adding anything
const MULTIPLES = [0, 2, 5, 10, 20, 50];
const MAX_EXTRAS = 500; // the app takes one more: your book
const RARE_TRIES = 6; // the catalog does not have the list of files of every rare torrent

/** How many bytes of other books come with a book: at least 50 MB with ×5, and never more than 1 GB. */
const extraSpace = (bookBytes, multiple) => Math.min(1e9, multiple * Math.max(1e7, +bookBytes || 0));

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
