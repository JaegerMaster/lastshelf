// The Last Shelf · torrent map: what is in the library and its buttons · SPDX-License-Identifier: AGPL-3.0-or-later
// whole.js draws it. A room is a kind of book, or a source; a bookcase is a collection and a book is a torrent.
// MAP comes from the catalog: grupos = [[collection, first, count], …] and
// celdas = [[people sharing, GB, % kept with the app, by how many people, name], …]

let MAP = null,
  SORT = "inside", // or "source"
  FILTER = "all",
  SELECTED = -1,
  MY_INDEX = -1;
let bookcases = [];
try {
  if (localStorage.getItem("rooms") === "source") SORT = "source";
} catch (_) {}

/* ---------------------------------------------------------------- what each thing is */

const LEVELS = [
  { id: "none", color: "--c0", matches: (people) => people <= 0 },
  { id: "one", color: "--s1", matches: (people) => people === 1 },
  { id: "few", color: "--s2", matches: (people) => people === 2 || people === 3 },
  { id: "safe", color: "--s3", matches: (people) => people >= 4 },
];
const FILTERS = {
  all: () => true,
  lost: (cell) => cell[0] <= 1,
  risk: (cell) => cell[0] === 2 || cell[0] === 3,
  safe: (cell) => cell[0] >= 4,
  kept: (cell) => cell[2] > 0,
};

const ROOMS = {
  inside: ["fiction", "nonfiction", "comics", "magazines", "papers", "chinese", "books", "uploads", "data"],
  source: ["libgen", "uploaded", "annas"],
};
const SMALL_KINDS = { theses: "papers", standards: "nonfiction", other: "uploads" }; // they share a room
const insideOf = (path) => SMALL_KINDS[kindId(path)] || kindId(path);
const sourceOf = (path) =>
  path.startsWith("external/") ? "libgen" : path.startsWith("aacid/upload_files_") ? "uploaded" : "annas";
const roomOf = (path) => (SORT === "inside" ? insideOf(path) : sourceOf(path));

function buildCollections() {
  bookcases = MAP.grupos
    .map(([path, first, count]) => {
      const books = Array.from({ length: count }, (_, i) => first + i);
      books.sort((a, b) => MAP.celdas[a][0] - MAP.celdas[b][0]); // the ones in danger, first
      const alone = books.filter((i) => MAP.celdas[i][0] === 1).length;
      return { path, name: collectionName(path), books, alone };
    })
    .sort((a, b) => b.books.length - a.books.length);
}
const bookcaseOf = (index) => bookcases.find((bookcase) => bookcase.books.includes(index));
const bookcasesIn = (room) => bookcases.filter((bookcase) => roomOf(bookcase.path) === room);

/** What fits on a spine: the date of an AACID torrent, or its name. */
const spineName = (name) => name.replace(/^.*?__(\d{4})(\d\d)(\d\d)T.*$/, "$1-$2-$3");
const hideTooltip = () => ($("#tooltip").style.display = "none");

/* ---------------------------------------------------------------- the page */

function sortChoice(sort) {
  return `<button class="button small" data-sort="${sort}" aria-pressed="${SORT === sort}">${esc(t("sort." + sort))}</button>`;
}
function filterChoice(id) {
  const count = MAP.celdas.filter(FILTERS[id]).length;
  return `<button class="button small ${id}" data-filter="${id}" aria-pressed="${FILTER === id}" ${count ? "" : "disabled"}>${esc(t("filter." + id))} <small>${num(count)}</small></button>`;
}
function zoomButton(id, key, text) {
  return `<button class="button small" id="${id}" title="${esc(t(key))}" aria-label="${esc(t(key))}">${esc(text)}</button>`;
}

function renderLibrary() {
  $("#library").innerHTML = `<div class="library-top">
      <h2>${esc(t("library"))}</h2>
      <button class="button small" id="surprise">${esc(t("surprise"))}</button>
    </div>
    <div class="library-bar">
      <span id="sort-label">${esc(t("sort"))}</span>
      <div class="choices" role="group" aria-labelledby="sort-label">${Object.keys(ROOMS).map(sortChoice).join("")}</div>
    </div>
    <div class="library-bar">
      <div class="choices" role="group" aria-label="${esc(t("filter"))}">${Object.keys(FILTERS).map(filterChoice).join("")}</div>
    </div>
    <div class="library-bar">
      <span class="hint">${esc(t("hint"))}</span>
      <div class="choices">${zoomButton("zoom-out", "zoom_out", "−")}${zoomButton("zoom-in", "zoom_in", "+")}${zoomButton("zoom-all", "zoom_all", t("zoom_all"))}</div>
    </div>
    <div id="whole"></div>`;
  WHOLE.show($("#whole"));
  const bytes = 1e9 * MAP.celdas.reduce((sum, cell) => sum + cell[1], 0);
  $("#totals").textContent = t("totals", { n: num(MAP.celdas.length), b: formatBytes(bytes), f: MAP.fecha });
}

/** Opens a random book, of the ones that pass the filter. */
function surprise() {
  const books = [...MAP.celdas.keys()].filter((index) => FILTERS[FILTER](MAP.celdas[index]));
  openPanel(books[Math.floor(Math.random() * books.length)]);
}

function openLibrary(map) {
  MAP = map;
  buildCollections();
  $("#loading").hidden = true;
  $("#library").hidden = false;
  renderLibrary();
}

function startLibrary() {
  const library = $("#library");
  library.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (button?.id === "surprise") {
      surprise();
    } else if (button?.id === "zoom-in") {
      WHOLE.zoomBy(1.8);
    } else if (button?.id === "zoom-out") {
      WHOLE.zoomBy(1 / 1.8);
    } else if (button?.id === "zoom-all") {
      WHOLE.flyHome();
    } else if (button?.dataset.sort) {
      SORT = button.dataset.sort;
      try {
        localStorage.setItem("rooms", SORT);
      } catch (_) {}
      renderLibrary();
      library.querySelector(`[data-sort="${SORT}"]`).focus();
    } else if (button?.dataset.filter) {
      FILTER = button.dataset.filter;
      renderLibrary();
      library.querySelector(`[data-filter="${FILTER}"]`).focus();
    }
  });
}
