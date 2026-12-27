// The Last Shelf · torrent map: the library you can walk into · SPDX-License-Identifier: AGPL-3.0-or-later
// Every collection is a bookcase and every torrent a book. Positions are in "book widths": a book is 1 wide.
// MAP comes from the catalog: grupos = [[collection, first, count], …] and
// celdas = [[people sharing, GB, % kept with the app, by how many people, name], …]

const BOOK_HEIGHT = 3.2;
const SHELF_HEIGHT = 3.7;
const MAX_SCALE = 40; // pixels per book width
const PICK_SCALE = 5; // from here on a book is big enough to click it
const NAME_SCALE = 20; // …and here its name fits on the spine

let MAP = null,
  FILTER = "", // "" or one of LEVELS / "kept": the rest fades out
  SELECTED = -1,
  MY_INDEX = -1;
let bookcases = [],
  rooms = [],
  worldHeight = 0,
  fitScale = 1;
const view = { x: 0, y: 0, scale: 0 };
const canvas = $("#map");

/* ---------------------------------------------------------------- what each thing is */

const LEVELS = [
  { id: "none", color: "--c0", matches: (people) => people <= 0 },
  { id: "one", color: "--s1", matches: (people) => people === 1 },
  { id: "few", color: "--s2", matches: (people) => people === 2 || people === 3 },
  { id: "safe", color: "--s3", matches: (people) => people >= 4 },
];
const sharedBy = (people) =>
  t("shared_by." + (people <= 0 ? 0 : people === 1 ? 1 : "many"), { n: num(people) });
const levelOf = (cell) => LEVELS.find((level) => level.matches(cell[0]));
const passesFilter = (cell) =>
  !FILTER || (FILTER === "kept" ? cell[2] > 0 : LEVELS.find((level) => level.id === FILTER).matches(cell[0]));

const KNOWN_NAMES = {
  duxiu: "DuXiu",
  hathitrust: "HathiTrust",
  ia: "Internet Archive",
  ia2_acsmpdf: "Internet Archive (PDF)",
  zlib: "Z-Library",
  zlib3: "Z-Library 3",
  scihub: "Sci-Hub",
  aa_misc_data: "Misc data",
};
/** aacid/upload_files_r_journals → R journals */
function collectionName(path) {
  const id = path
    .split("/")
    .pop()
    .replace(/^upload_files_/, "")
    .replace(/_files$/, "");
  if (KNOWN_NAMES[id]) return KNOWN_NAMES[id];
  const name = id
    .replace(/^libgen_(li|rs)_/, "libgen.$1 ")
    .replace("academia_edu", "academia.edu")
    .replace("non_fic", "non-fiction")
    .replace(/fic$/, "fiction")
    .replace("standarts", "standards")
    .replace(/_/g, " ");
  return name[0].toUpperCase() + name.slice(1);
}
const shortName = (path) =>
  String(path || "")
    .split("/")
    .pop()
    .replace(/\.torrent$/, "")
    .replace(/annas_archive_(data|meta)__aacid__/, "");
/** What fits on a spine: the date of an AACID torrent, or its name. */
const spineName = (name) => name.replace(/^.*?__(\d{4})(\d\d)(\d\d)T.*$/, "$1-$2-$3");

const ROOMS = [
  { id: "libgen", has: (path) => path.startsWith("external/") },
  { id: "uploads", has: (path) => path.startsWith("aacid/upload_files_") },
  { id: "annas", has: () => true },
];

/* ---------------------------------------------------------------- where each thing goes */

function buildCollections() {
  const collections = MAP.grupos.map(([path, first, count]) => {
    const books = Array.from({ length: count }, (_, i) => first + i);
    books.sort((a, b) => MAP.celdas[a][0] - MAP.celdas[b][0]); // the ones in danger, first
    const alone = books.filter((i) => MAP.celdas[i][0] === 1).length;
    return { path, name: collectionName(path), books, alone };
  });
  collections.sort((a, b) => b.books.length - a.books.length);
  rooms = ROOMS.map(({ id }) => ({ id, bookcases: [] }));
  for (const collection of collections)
    rooms[ROOMS.findIndex((room) => room.has(collection.path))].bookcases.push(collection);
  rooms = rooms.filter((room) => room.bookcases.length);
  bookcases = rooms.flatMap((room) => room.bookcases);
}

/** Places everything so that the library is `width` pixels wide at `scale`. Returns its height in pixels. */
function placeAt(scale, width) {
  const total = width / scale;
  const [gap, sign, heading, minimum] = [10, 15, 30, 58].map((pixels) => pixels / scale);
  let y = 0;
  for (const room of rooms) {
    room.y = y;
    room.height = heading;
    y += heading;
    for (let start = 0; start < room.bookcases.length;) {
      const row = fillRow(room.bookcases, start, { total, gap, minimum });
      let x = 0;
      for (const [k, columns] of row.columns.entries()) {
        const height = sign + row.shelves * SHELF_HEIGHT;
        Object.assign(room.bookcases[start + k], { x, y, columns, width: columns, height, sign });
        x += columns + gap;
      }
      y += sign + row.shelves * SHELF_HEIGHT + gap;
      start += row.columns.length;
    }
  }
  worldHeight = y;
  return y * scale;
}

/** Adds bookcases to a row until the first one, the biggest, stops being too wide. */
function fillRow(all, start, { total, gap, minimum }) {
  const columnsWith = (shelves, count) =>
    all
      .slice(start, start + count)
      .map((bookcase) => Math.ceil(Math.max(minimum, bookcase.books.length / shelves)));
  const widthOf = (columns) => columns.reduce((a, b) => a + b + gap, -gap);
  let best = null;
  for (let count = 1; count <= all.length - start; count++) {
    if (widthOf(columnsWith(Infinity, count)) > total && best) break;
    let shelves = 1;
    while (widthOf(columnsWith(shelves, count)) > total && shelves < 5000) shelves++;
    best = { shelves, columns: columnsWith(shelves, count) };
    const isWide = best.columns[0] / (shelves * SHELF_HEIGHT) > 1.7;
    if (!isWide) break;
  }
  return best;
}

/** Looks for the biggest scale at which the whole library fits in the window. */
function layoutLibrary() {
  const { clientWidth: width, clientHeight: height } = canvas;
  let [low, high] = [0.3, 12];
  for (let i = 0; i < 16; i++) {
    const middle = (low + high) / 2;
    if (placeAt(middle, width) <= height) low = middle;
    else high = middle;
  }
  placeAt(low, width);
  fitScale = low;
}

function bookPosition(bookcase, order) {
  return {
    x: bookcase.x + (order % bookcase.columns),
    y: bookcase.y + bookcase.sign + Math.floor(order / bookcase.columns) * SHELF_HEIGHT,
  };
}
const bookcaseOf = (index) => bookcases.find((bookcase) => bookcase.books.includes(index));

/* ---------------------------------------------------------------- drawing */

function fitText(ctx, text, width) {
  if (ctx.measureText(text).width <= width) return text;
  let end = text.length;
  while (end > 1 && ctx.measureText(text.slice(0, end) + "…").width > width) end--;
  return end > 1 ? text.slice(0, end) + "…" : "";
}

function paint() {
  const { clientWidth: width, clientHeight: height } = canvas;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  const style = getComputedStyle(document.documentElement);
  const css = (name) => style.getPropertyValue(name).trim();
  const theme = { ink: css("--ink"), muted: css("--muted"), line: css("--border"), serif: css("--serif") };
  const colors = new Map(LEVELS.map((level) => [level, css(level.color)]));

  for (const room of rooms) {
    ctx.fillStyle = theme.ink;
    const size = Math.min(34, room.height * view.scale * 0.56);
    ctx.font = `500 ${size}px ${theme.serif}`;
    const text = fitText(ctx, t("room." + room.id), width);
    ctx.fillText(text, Math.max(0, -view.x * view.scale), (room.y + room.height * 0.7 - view.y) * view.scale);
  }
  for (const bookcase of bookcases) {
    const top = (bookcase.y - view.y) * view.scale;
    const left = (bookcase.x - view.x) * view.scale;
    const isVisible =
      top < height &&
      left < width &&
      top + bookcase.height * view.scale > 0 &&
      left + bookcase.width * view.scale > 0;
    if (!isVisible) continue;
    drawSign(ctx, bookcase, left, top, theme);
    drawBooks(ctx, bookcase, { width, height, theme, colors });
  }
  for (const index of new Set([MY_INDEX, SELECTED])) if (index >= 0) drawMarker(ctx, index, theme);
  canvas.style.touchAction = view.scale > fitScale * 1.01 ? "none" : "pan-y";
  $("#zoom-out").disabled = $("#zoom-all").disabled = view.scale <= fitScale * 1.01;
  $("#zoom-in").disabled = view.scale >= MAX_SCALE;
  $("#go-to").value = view.scale > fitScale * 1.3 ? mainBookcase().path : "";
}

function drawSign(ctx, bookcase, left, top, theme) {
  const band = bookcase.sign * view.scale;
  const width = bookcase.width * view.scale;
  const x = Math.max(left, 0); // the sign stays in sight while you walk along a wide bookcase
  const space = left + width - x;
  const size = Math.min(26, band * 0.72);
  const baseline = top + band - Math.max(4, band * 0.2);
  ctx.fillStyle = theme.ink;
  ctx.font = `600 ${size}px system-ui, sans-serif`;
  const name = fitText(ctx, bookcase.name, space);
  ctx.fillText(name, x, baseline);
  const used = ctx.measureText(name).width + size * 0.6;
  ctx.fillStyle = theme.muted;
  ctx.font = `${size * 0.85}px system-ui, sans-serif`;
  const count = num(bookcase.books.length);
  if (name === bookcase.name && used + ctx.measureText(count).width <= space)
    ctx.fillText(count, x + used, baseline);
}

function drawBooks(ctx, bookcase, { width, height, theme, colors }) {
  const { scale } = view;
  const firstShelf = (bookcase.y + bookcase.sign - view.y) * scale;
  const left = (bookcase.x - view.x) * scale;
  const spine = scale * (1 - 0.16 * fadeIn(scale, 2, 5)); // the gap between books opens little by little
  const tall = BOOK_HEIGHT * scale;
  const shelves = Math.ceil(bookcase.books.length / bookcase.columns);
  const from = Math.max(0, Math.floor(-firstShelf / (SHELF_HEIGHT * scale)));
  const to = Math.min(shelves, Math.ceil((height - firstShelf) / (SHELF_HEIGHT * scale)));
  for (let shelf = from; shelf < to; shelf++) {
    const y = firstShelf + shelf * SHELF_HEIGHT * scale;
    ctx.globalAlpha = 1;
    ctx.fillStyle = theme.line;
    ctx.fillRect(left, y + tall, bookcase.width * scale, Math.max(0.5, scale * 0.12));
    const books = bookcase.books.slice(shelf * bookcase.columns, (shelf + 1) * bookcase.columns);
    for (const [column, index] of books.entries()) {
      const x = left + column * scale;
      if (x > width || x + scale < 0) continue;
      const cell = MAP.celdas[index];
      ctx.globalAlpha = passesFilter(cell) ? 1 : 0.13;
      ctx.fillStyle = colors.get(levelOf(cell));
      ctx.fillRect(x, y, spine, tall);
      if (cell[2] > 0) {
        ctx.fillStyle = theme.ink; // the label of the library, on the books someone keeps with the app
        ctx.fillRect(x, y + tall * 0.8, spine, tall * 0.12);
      }
      if (scale > NAME_SCALE) drawSpineName(ctx, cell, x + spine / 2, y, scale);
    }
  }
  ctx.globalAlpha = 1;
}

/** 0 up to `from`, 1 from `to` on, and in between little by little. */
const fadeIn = (value, from, to) => Math.min(1, Math.max(0, (value - from) / (to - from)));

function drawSpineName(ctx, cell, x, y, scale) {
  ctx.save();
  ctx.globalAlpha *= fadeIn(scale, NAME_SCALE, NAME_SCALE + 6);
  ctx.translate(x, y + scale * 0.2);
  ctx.rotate(Math.PI / 2);
  ctx.font = `600 ${Math.min(14, scale * 0.36)}px system-ui, sans-serif`;
  ctx.textBaseline = "middle";
  ctx.fillStyle = levelOf(cell).id === "few" ? "#1c1300" : "#fff";
  ctx.fillText(fitText(ctx, spineName(cell[4] || ""), BOOK_HEIGHT * scale * 0.72), 0, 0);
  ctx.restore();
}

/** A ring around the open book, and a bigger one with a label for the torrent you came from the app with. */
function drawMarker(ctx, index, theme) {
  const bookcase = bookcaseOf(index);
  const position = bookPosition(bookcase, bookcase.books.indexOf(index));
  const x = (position.x - view.x) * view.scale;
  const y = (position.y - view.y) * view.scale;
  const isMine = index === MY_INDEX;
  const amber = "#f59e0b";
  ctx.strokeStyle = isMine ? amber : theme.ink;
  ctx.lineWidth = 3;
  ctx.strokeRect(x - 3, y - 3, view.scale + 5, BOOK_HEIGHT * view.scale + 6);
  if (!isMine) return;
  ctx.font = "700 12px system-ui, sans-serif";
  const text = "★ " + t("your_torrent");
  ctx.fillStyle = amber;
  ctx.fillRect(x - 4, y - 24, ctx.measureText(text).width + 12, 20);
  ctx.fillStyle = "#1c1300";
  ctx.fillText(text, x + 2, y - 10);
}

/* ---------------------------------------------------------------- moving around */

const clampScale = (scale) => Math.min(MAX_SCALE, Math.max(fitScale, scale));
/** The nearest view that doesn't leave the library. */
function clampView(x, y, scale) {
  const { clientWidth, clientHeight } = canvas;
  const clamped = clampScale(scale);
  const width = clientWidth / clamped;
  const height = clientHeight / clamped;
  return {
    x: Math.min(Math.max(0, x), clientWidth / fitScale - width),
    y: height >= worldHeight ? 0 : Math.min(Math.max(0, y), worldHeight - height),
    scale: clamped,
  };
}
function setView(x, y, scale) {
  Object.assign(view, clampView(x, y, scale));
  drawMap();
}
/** Zooms so that what is under (px, py) stays there. */
function zoomAt(px, py, scale) {
  const next = clampScale(scale);
  setView(view.x + px / view.scale - px / next, view.y + py / view.scale - py / next, next);
}

// One loop for everything that moves: at most one drawing per frame, however many events arrive.
let motion = null; // moves the view one frame: motion(now, elapsed) returns true while it has to go on
let needsPaint = false;
let frame = 0;
let lastFrame = 0;
function tick(now) {
  frame = 0;
  const elapsed = Math.min(50, now - lastFrame); // after a pause, don't jump
  lastFrame = now;
  if (motion && !motion(now, elapsed)) motion = null;
  if (needsPaint) paint();
  needsPaint = false;
  if (motion) wake();
}
function wake() {
  if (!frame) frame = requestAnimationFrame(tick);
}
function drawMap() {
  if (!MAP || !view.scale) return;
  needsPaint = true;
  wake();
}
function move(step) {
  if (!motion) lastFrame = performance.now();
  motion = step;
  wake();
}
const stopMoving = () => (motion = zoomGoal = null);
const prefersStill = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Zooms towards a goal. More wheel or more clicks move the goal, and the view glides after it. */
let zoomGoal = null;
function zoomTowards(px, py, factor) {
  const scale = clampScale((zoomGoal?.scale ?? view.scale) * factor);
  if (prefersStill()) return zoomAt(px, py, scale);
  zoomGoal = { px, py, scale };
  move((now, elapsed) => {
    const left = Math.log(zoomGoal.scale / view.scale) * Math.exp(-elapsed / 85);
    const arrived = Math.abs(left) < 0.002;
    zoomAt(zoomGoal.px, zoomGoal.py, arrived ? zoomGoal.scale : zoomGoal.scale / Math.exp(left));
    if (arrived) zoomGoal = null;
    return !arrived;
  });
}
const zoomBy = (factor) => zoomTowards(canvas.clientWidth / 2, canvas.clientHeight / 2, factor);

/** Travels to another place. The longer the way, the longer it takes. */
function flyTo(x, y, scale) {
  stopMoving();
  const start = { ...view };
  const end = clampView(x, y, scale);
  if (prefersStill()) return setView(end.x, end.y, end.scale);
  const zoom = end.scale / start.scale;
  const duration = Math.min(1000, 450 + 130 * Math.abs(Math.log2(zoom)));
  const began = performance.now();
  move((now) => {
    const time = Math.min(1, Math.max(0, now - began) / duration);
    const eased = time * time * time * (time * (6 * time - 15) + 10); // starts and stops softly
    const current = start.scale * zoom ** eased;
    // moving in step with the zoom keeps the target from sliding out of the window on the way
    const moved = Math.abs(zoom - 1) < 0.001 ? eased : (1 - start.scale / current) / (1 - 1 / zoom);
    setView(start.x + (end.x - start.x) * moved, start.y + (end.y - start.y) * moved, current);
    return time < 1;
  });
}
const centerOn = (x, y, scale) =>
  flyTo(x - canvas.clientWidth / scale / 2, y - canvas.clientHeight / scale / 2, scale);
const scaleToFit = ({ width, height }) =>
  Math.min(MAX_SCALE, (canvas.clientWidth * 0.94) / width, (canvas.clientHeight * 0.94) / height);

function flyToBookcase(bookcase) {
  const scale = scaleToFit(bookcase);
  const x = bookcase.x + bookcase.width / 2 - canvas.clientWidth / scale / 2;
  flyTo(x, bookcase.y - 8 / scale, scale); // its sign at the top of the window
}
function flyToBook(index) {
  const bookcase = bookcaseOf(index);
  const { x, y } = bookPosition(bookcase, bookcase.books.indexOf(index));
  centerOn(x + 0.5, y + BOOK_HEIGHT / 2, Math.max(view.scale, 26));
}
const flyHome = () => flyTo(0, 0, fitScale);
/* ---------------------------------------------------------------- pointing at things */

function thingAt(px, py) {
  const x = view.x + px / view.scale;
  const y = view.y + py / view.scale;
  const bookcase = bookcases.find((b) => x >= b.x && x < b.x + b.width && y >= b.y && y < b.y + b.height);
  if (!bookcase) return {};
  const shelf = Math.floor((y - bookcase.y - bookcase.sign) / SHELF_HEIGHT);
  const index = shelf < 0 ? undefined : bookcase.books[shelf * bookcase.columns + Math.floor(x - bookcase.x)];
  return { bookcase, index: view.scale >= PICK_SCALE ? index : undefined };
}
/** The bookcase that takes up most of the window. */
function mainBookcase() {
  const overlap = (start, size, from, length) =>
    Math.max(0, Math.min(start + size, from + length) - Math.max(start, from));
  const visibleArea = (b) =>
    overlap(b.x, b.width, view.x, canvas.clientWidth / view.scale) *
    overlap(b.y, b.height, view.y, canvas.clientHeight / view.scale);
  return bookcases.reduce((best, b) => (visibleArea(b) > visibleArea(best) ? b : best));
}

function showTooltip(event) {
  const { bookcase, index } = thingAt(event.offsetX, event.offsetY);
  const tooltip = $("#tooltip");
  tooltip.style.display = bookcase ? "block" : "none";
  canvas.style.cursor = bookcase ? "pointer" : "grab";
  if (!bookcase) return;
  let lines;
  if (index === undefined) {
    const facts = [
      t("bookcase.torrents", { n: num(bookcase.books.length) }),
      t("bookcase.alone", { n: num(bookcase.alone) }),
    ];
    lines = [bookcase.name, facts.join(" · ")];
  } else {
    const [people, gigabytes, percent, keepers, name] = MAP.celdas[index];
    const facts = [sharedBy(people), formatBytes(1e9 * gigabytes)];
    if (percent > 0) facts.push(t("covered", { p: percent, n: keepers }));
    lines = [name || bookcase.name, facts.join(" · ")];
  }
  tooltip.innerHTML = `<b>${esc(lines[0])}</b>${esc(lines[1])}`;
  tooltip.style.left = Math.min(event.clientX + 14, innerWidth - tooltip.offsetWidth - 8) + "px";
  tooltip.style.top = Math.min(event.clientY + 14, innerHeight - tooltip.offsetHeight - 8) + "px";
}
const hideTooltip = () => ($("#tooltip").style.display = "none");

/** Far away a click walks up to the bookcase; close enough, it takes the book. */
function clickAt(px, py) {
  const { bookcase, index } = thingAt(px, py);
  if (!bookcase) return;
  if (index !== undefined) return openPanel(index);
  if (scaleToFit(bookcase) > view.scale * 1.15) return flyToBookcase(bookcase);
  centerOn(view.x + px / view.scale, view.y + py / view.scale, PICK_SCALE * 2.5);
}

/** Drag to move, pinch to zoom. */
function listenToPointers() {
  const pointers = new Map();
  let travelled = 0;
  const pinch = () => {
    const [a, b] = [...pointers.values()];
    return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, distance: Math.hypot(a.x - b.x, a.y - b.y) || 1 };
  };
  canvas.addEventListener("pointerdown", (event) => {
    stopMoving();
    if (!pointers.size) travelled = 0;
    pointers.set(event.pointerId, { x: event.offsetX, y: event.offsetY });
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", (event) => {
    const last = pointers.get(event.pointerId);
    if (!last) return event.pointerType === "mouse" && showTooltip(event);
    const before = pointers.size === 2 && pinch();
    const point = { x: event.offsetX, y: event.offsetY };
    pointers.set(event.pointerId, point);
    travelled += Math.hypot(point.x - last.x, point.y - last.y);
    if (before) {
      const after = pinch();
      travelled = Infinity; // a pinch never counts as a click
      zoomAt(after.x, after.y, (view.scale * after.distance) / before.distance);
    } else if (pointers.size === 1 && travelled > 5) {
      hideTooltip();
      setView(view.x - (point.x - last.x) / view.scale, view.y - (point.y - last.y) / view.scale, view.scale);
    }
  });
  canvas.addEventListener("pointerup", (event) => {
    if (pointers.delete(event.pointerId) && !pointers.size && travelled <= 5)
      clickAt(event.offsetX, event.offsetY);
  });
  canvas.addEventListener("pointercancel", (event) => pointers.delete(event.pointerId));
  canvas.addEventListener("pointerleave", hideTooltip);
}

function listenToKeys() {
  const pan = (dx, dy) => () => {
    stopMoving();
    setView(view.x + dx / view.scale, view.y + dy / view.scale, view.scale);
  };
  const keys = {
    "+": () => zoomBy(1.8),
    "=": () => zoomBy(1.8),
    "-": () => zoomBy(1 / 1.8),
    0: flyHome,
    ArrowLeft: pan(-80, 0),
    ArrowRight: pan(80, 0),
    ArrowUp: pan(0, -80),
    ArrowDown: pan(0, 80),
    Enter: () => openPanel(mainBookcase().books[0]),
  };
  canvas.addEventListener("keydown", (event) => {
    if (!keys[event.key] || event.ctrlKey || event.metaKey || !MAP) return;
    event.preventDefault();
    keys[event.key]();
  });
}

/* ---------------------------------------------------------------- the numbers and the controls */

function renderFilters() {
  const cells = MAP.celdas;
  const percent = (count) => {
    const value = (100 * count) / cells.length;
    return value > 0 && value < 1 ? "<1%" : Math.round(value) + "%";
  };
  const filters = LEVELS.map((level) => ({
    id: level.id,
    color: `var(${level.color})`,
    count: cells.filter((cell) => level.matches(cell[0])).length,
  })).filter((filter) => filter.count);
  filters.push({ id: "kept", color: "", count: cells.filter((cell) => cell[2] > 0).length });
  $("#filters").innerHTML = filters
    .map(
      ({ id, color, count }) => `<button data-filter="${id}" aria-pressed="${FILTER === id}">
        <b>${num(count)} <small>${percent(count)}</small></b>
        <span><i class="${id}" style="background:${color}"></i>${esc(t("level." + id))}</span>
      </button>`,
    )
    .join("");
  const bytes = 1e9 * cells.reduce((sum, cell) => sum + cell[1], 0);
  $("#totals").textContent = t("totals", { n: num(cells.length), b: formatBytes(bytes), f: MAP.fecha });
}

function renderGoTo() {
  const option = ({ path, name, books }) =>
    `<option value="${esc(path)}">${esc(name)} · ${num(books.length)}</option>`;
  $("#go-to").innerHTML =
    `<option value="">${esc(t("whole_library"))}</option>` +
    rooms
      .map(
        (room) =>
          `<optgroup label="${esc(t("room." + room.id))}">${room.bookcases.map(option).join("")}</optgroup>`,
      )
      .join("");
}

function openLibrary(map) {
  MAP = map;
  $("#loading").hidden = true;
  $("#library").hidden = false;
  buildCollections();
  layoutLibrary();
  setView(0, 0, fitScale);
  renderLibrary();
}
function renderLibrary() {
  renderFilters();
  renderGoTo();
  for (const id of ["zoom-in", "zoom-out", "zoom-all"]) $("#" + id).title = t(id.replace("-", "_"));
  drawMap();
}

/** Sideways walks along the shelves when you are close. Up and down keeps scrolling the page. */
function scrollSideways(event) {
  const isSideways = Math.abs(event.deltaX) > Math.abs(event.deltaY);
  if (!isSideways || view.scale <= fitScale * 1.01) return;
  event.preventDefault(); // at the end of a shelf too: there the browser would go back a page
  stopMoving();
  hideTooltip();
  const pixels = event.deltaMode === 1 ? event.deltaX * 33 : event.deltaX;
  setView(view.x + pixels / view.scale, view.y, view.scale);
}

function listenToWheel() {
  const onWheel = (event) => {
    if (!event.ctrlKey && !event.metaKey) return scrollSideways(event);
    event.preventDefault();
    const pixels = event.deltaMode === 1 ? event.deltaY * 33 : event.deltaY;
    // a notch of a mouse wheel is worth 100 or more, a trackpad sends many small steps
    zoomTowards(event.offsetX, event.offsetY, Math.exp(-Math.min(45, Math.max(-45, pixels)) * 0.01));
  };
  canvas.addEventListener("wheel", onWheel, { passive: false });

  // Safari on a Mac tells about trackpad pinches with its own events. On a touch screen the pointers already do it.
  if (navigator.maxTouchPoints) return;
  let startScale = 1;
  canvas.addEventListener("gesturestart", (event) => {
    event.preventDefault();
    stopMoving();
    startScale = view.scale;
  });
  canvas.addEventListener("gesturechange", (event) => {
    event.preventDefault();
    const box = canvas.getBoundingClientRect();
    if (event.scale) zoomAt(event.clientX - box.left, event.clientY - box.top, startScale * event.scale);
  });
}

function startLibrary() {
  listenToPointers();
  listenToKeys();
  listenToWheel();
  $("#zoom-in").addEventListener("click", () => zoomBy(1.8));
  $("#zoom-out").addEventListener("click", () => zoomBy(1 / 1.8));
  $("#zoom-all").addEventListener("click", flyHome);
  $("#go-to").addEventListener("change", (event) => {
    const bookcase = bookcases.find((b) => b.path === event.target.value);
    if (bookcase) flyToBookcase(bookcase);
    else flyHome();
  });
  $("#filters").addEventListener("click", (event) => {
    const button = event.target.closest("[data-filter]");
    if (!button) return;
    FILTER = FILTER === button.dataset.filter ? "" : button.dataset.filter;
    for (const other of $("#filters").children)
      other.setAttribute("aria-pressed", other.dataset.filter === FILTER);
    drawMap();
  });
  new ResizeObserver(() => {
    if (!MAP || !canvas.clientWidth) return;
    stopMoving();
    const zoom = view.scale / fitScale;
    const [x, y] = [view.x * fitScale, view.y * fitScale];
    layoutLibrary();
    setView(x / fitScale, y / fitScale, zoom * fitScale);
  }).observe(canvas);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", drawMap);
}
