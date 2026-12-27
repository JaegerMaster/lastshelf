// The Last Shelf · torrent map: the whole library at once, to zoom and drag · SPDX-License-Identifier: AGPL-3.0-or-later
// Positions are in "book widths": a book is 1 wide. From far the colour of a book is
// how many people share it; from near they look like real books, and the ones in danger have a ribbon.

const WHOLE = (() => {
  const BOOK_HEIGHT = 3.2;
  const SHELF_HEIGHT = 3.7;
  const MAX_SCALE = 40; // pixels per book width
  const PICK_SCALE = 5; // from here on a book is big enough to click it
  const NAME_SCALE = 20; // …and here its name fits on the spine

  const SPINES = ["#2f5fb3", "#0f766e", "#6b4fa3", "#475569", "#7a4b2a", "#3f6b3a", "#1e3a6e", "#8a3f6b"]; // no red or orange: those are the ribbons

  let bookcases = [],
    hovered = -1,
    rooms = [],
    worldHeight = 0,
    fitScale = 1,
    sorted = ""; // the order the rooms were placed in
  const view = { x: 0, y: 0, scale: 0 };
  const canvas = document.createElement("canvas"); // always the same one, so it remembers where you were
  canvas.id = "map";
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "application");
  const levelOf = (cell) => LEVELS.find((level) => level.matches(cell[0]));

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
    const theme = { ink: css("--ink"), muted: css("--muted"), line: "#a16207", serif: css("--serif") };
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
        ctx.globalAlpha = FILTERS[FILTER](cell) ? 1 : 0.13;
        const level = levelOf(cell);
        const near = nearness(scale);
        if (near > 0) {
          drawRealBook(ctx, index, { x, y, spine, tall, near, color: colors.get(level), level });
          continue;
        }
        ctx.fillStyle = colors.get(level);
        ctx.fillRect(x, y, spine, tall);
        if (cell[2] > 0) {
          ctx.fillStyle = theme.ink; // the label of the library, on the books someone keeps with the app
          ctx.fillRect(x, y + tall * 0.8, spine, tall * 0.12);
        }
      }
    }
    ctx.globalAlpha = 1;
  }

  /** 0 up to `from`, 1 from `to` on, and in between little by little. */
  const fadeIn = (value, from, to) => Math.min(1, Math.max(0, (value - from) / (to - from)));

  /** 0 from far, where the colour tells how many people share a book, and 1 from near, where it has its own. */
  const nearness = (scale) => fadeIn(scale, 8, 12);
  /** How much of its shelf a book leaves free above it. The height and the colour of a book mean nothing. */
  const mixUp = (index) => (index * 2654435761) >>> 0;
  function airAbove(index) {
    const lifted = index === hovered || index === SELECTED ? 0.07 : 0;
    return BOOK_HEIGHT * nearness(view.scale) * (0.05 + ((mixUp(index) >>> 8) % 14) / 100 - lifted);
  }

  function drawRealBook(ctx, index, { x, y, spine, tall, near, color, level }) {
    const { scale } = view;
    const cell = MAP.celdas[index];
    const visible = ctx.globalAlpha;
    const top = y + airAbove(index) * scale;
    const height = y + tall - top;
    const cover = (style, alpha) => {
      ctx.globalAlpha = visible * alpha;
      ctx.fillStyle = style;
      ctx.beginPath();
      ctx.roundRect(x, top, spine, height, [spine * 0.12, spine * 0.12, 0, 0]);
      ctx.fill();
    };
    cover(color, 1);
    cover(SPINES[mixUp(index) % SPINES.length], near);
    ctx.globalAlpha = visible * near;
    ctx.fillStyle = "rgb(255 255 255 / 0.28)"; // the two bands of the binding
    ctx.fillRect(x, y + tall - scale * 0.2, spine, scale * 0.06);
    ctx.fillRect(x, top + scale * 0.14, spine, scale * 0.06);
    if (cell[2] > 0) {
      ctx.fillStyle = "#f5efe0"; // the label of the library, on the books someone keeps with the app
      ctx.fillRect(x + spine * 0.12, y + tall - scale * 0.56, spine * 0.76, scale * 0.26);
    }
    if (level.id !== "safe") {
      const [left, right, up, down] = [x + spine * 0.34, x + spine * 0.66, top - scale * 0.14, top + scale * 0.4];
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.moveTo(left, up);
      ctx.lineTo(right, up);
      ctx.lineTo(right, down);
      ctx.lineTo(x + spine / 2, down - scale * 0.14);
      ctx.lineTo(left, down);
      ctx.fill();
    }
    ctx.globalAlpha = visible;
    if (scale <= NAME_SCALE) return;
    const above = scale * (level.id === "safe" ? 0.32 : 0.5);
    const below = scale * (cell[2] > 0 ? 0.62 : 0.26);
    drawSpineName(ctx, cell, x + spine / 2, top + above, height - above - below);
  }

  function drawSpineName(ctx, cell, x, y, length) {
    const { scale } = view;
    ctx.save();
    ctx.globalAlpha *= fadeIn(scale, NAME_SCALE, NAME_SCALE + 6);
    ctx.translate(x, y);
    ctx.rotate(Math.PI / 2);
    ctx.font = `600 ${Math.min(14, scale * 0.33)}px system-ui, sans-serif`;
    ctx.textBaseline = "middle";
    ctx.fillStyle = "#fff";
    ctx.fillText(fitText(ctx, spineName(cell[4] || ""), length), 0, 0);
    ctx.restore();
  }

  /** A ring around the open book, and a bigger one with a label for the torrent you came from the app with. */
  function drawMarker(ctx, index, theme) {
    const bookcase = bookcaseOf(index);
    const position = bookPosition(bookcase, bookcase.books.indexOf(index));
    const x = (position.x - view.x) * view.scale;
    const air = airAbove(index);
    const y = (position.y + air - view.y) * view.scale;
    const isMine = index === MY_INDEX;
    const amber = "#f59e0b";
    ctx.strokeStyle = isMine ? amber : theme.ink;
    ctx.lineWidth = 3;
    ctx.strokeRect(x - 3, y - 3, view.scale + 5, (BOOK_HEIGHT - air) * view.scale + 6);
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
    if (!view.scale || !canvas.isConnected) return;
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

  /** From one shelf to another far away: zooms out, crosses the library and zooms in there. (van Wijk & Nuij, 2003) */
  function hopTo(end) {
    const { clientWidth: width, clientHeight: height } = canvas;
    const middle = ({ x, y, scale }) => [x + width / scale / 2, y + height / scale / 2];
    const [[x0, y0], [x1, y1]] = [middle(view), middle(end)];
    const [w0, w1] = [width / view.scale, width / end.scale];
    const bend = 1.4; // the higher, the further out it goes
    const way = bend ** 2 * Math.hypot(x1 - x0, y1 - y0);
    const from = -Math.asinh((w1 ** 2 - w0 ** 2 + way ** 2) / (2 * w0 * way));
    const to = -Math.asinh((w1 ** 2 - w0 ** 2 - way ** 2) / (2 * w1 * way));
    const duration = Math.min(1900, 900 + 110 * (to - from));
    const began = performance.now();
    move((now) => {
      const time = Math.min(1, Math.max(0, now - began) / duration);
      if (time === 1) return setView(end.x, end.y, end.scale), false;
      const eased = time * time * (3 - 2 * time);
      const at = from + (to - from) * eased;
      const moved = (w0 / way) * (Math.cosh(from) * Math.tanh(at) - Math.sinh(from));
      const scale = clampScale((width / w0) * (Math.cosh(at) / Math.cosh(from)));
      const [x, y] = [x0 + (x1 - x0) * moved, y0 + (y1 - y0) * moved];
      setView(x - width / scale / 2, y - height / scale / 2, scale);
      return true;
    });
  }
  /** Travels to another place. The longer the way, the longer it takes. */
  function flyTo(x, y, scale) {
    hideTooltip(); // what it was about moves away
    stopMoving();
    const end = clampView(x, y, scale);
    if (prefersStill()) return setView(end.x, end.y, end.scale);
    const [aside, down] = [end.x - view.x, end.y - view.y];
    const far = Math.hypot(aside, down) / (canvas.clientWidth / end.scale);
    if (far > 1.5 && Math.min(view.scale, end.scale) >= PICK_SCALE) return hopTo(end);
    const start = { ...view };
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
    const scale = Math.max(view.scale, 26);
    centerOn(x + 0.5, y + BOOK_HEIGHT / 2, scale);
    const end = clampView(x + 0.5 - canvas.clientWidth / scale / 2, 0, scale);
    return { left: canvas.getBoundingClientRect().left + (x - end.x) * scale, width: scale };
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

  function hover(index) {
    if (hovered === index) return;
    hovered = index;
    drawMap();
  }
  function showTooltip(event) {
    const { bookcase, index } = thingAt(event.offsetX, event.offsetY);
    hover(index ?? -1);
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
    canvas.addEventListener("pointerleave", () => {
      hideTooltip();
      hover(-1);
    });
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

  /* ---------------------------------------------------------------- putting it on the page */

  function show(box) {
    box.append(canvas);
    canvas.setAttribute("aria-label", t("map_label"));
    if (sorted !== SORT) {
      sorted = SORT;
      rooms = ROOMS[SORT].map((id) => ({ id, bookcases: bookcasesIn(id).map((bookcase) => ({ ...bookcase })) }));
      rooms = rooms.filter((room) => room.bookcases.length);
      bookcases = rooms.flatMap((room) => room.bookcases);
      layoutLibrary();
      setView(0, 0, fitScale);
    }
    drawMap();
  }

  listenToPointers();
  listenToKeys();
  listenToWheel();
  new ResizeObserver(() => {
    if (!sorted || !canvas.clientWidth) return;
    stopMoving();
    const zoom = view.scale / fitScale;
    const [x, y] = [view.x * fitScale, view.y * fitScale];
    layoutLibrary();
    setView(x / fitScale, y / fitScale, zoom * fitScale);
  }).observe(canvas);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", drawMap);

  return { show, flyToBook, flyHome, zoomBy, draw: drawMap };
})();
