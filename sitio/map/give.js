// The Last Shelf · torrent map: which torrents to share with the space you have · SPDX-License-Identifier: AGPL-3.0-or-later

const MAX_MAGNETS = 200; // the catalog gives the magnets one by one
const MAGNETS_AT_ONCE = 4;
let GIVEN = null, // {state: "loading" | "ready" | "none" | "failed", done, of, magnets, gb}
  givingTurn = 0;

function shuffle(items) {
  for (let i = items.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [items[i], items[j]] = [items[j], items[i]];
  }
  return items;
}

/** The numbers of the torrents that fit in `gb`. Shuffled, so that not everybody gets the same ones. */
function chooseTorrents(cells, gb, strategy) {
  const withPeople = (from, to) =>
    shuffle([...cells.keys()].filter((i) => cells[i][0] >= from && cells[i][0] <= to && cells[i][1] > 0));
  const alone = withPeople(1, 1),
    few = withPeople(2, 3),
    chosen = new Set();
  let free = gb;
  const fill = (indexes, space, limit) => {
    for (const index of indexes) {
      if (chosen.size >= limit) return;
      const size = cells[index][1];
      if (chosen.has(index) || size > space) continue;
      chosen.add(index);
      space -= size;
      free -= size;
    }
  };
  if (strategy === "mixed") {
    fill(alone, gb / 2, MAX_MAGNETS / 2);
    fill(few, free, MAX_MAGNETS);
  }
  fill(alone, free, MAX_MAGNETS);
  fill(few, free, MAX_MAGNETS);
  return [...chosen];
}

function renderGive() {
  const box = $("#give-result");
  if (!GIVEN) return;
  const { state, done, of, magnets, gb } = GIVEN;
  if (state !== "ready") {
    box.innerHTML = `<p class="sub">${esc(t("give." + state, { a: num(done), b: num(of) }))}</p>`;
    return;
  }
  const notes = [
    of > magnets.length && t("give.missing", { n: num(of - magnets.length) }),
    of >= MAX_MAGNETS && t("give.limit", { n: num(MAX_MAGNETS) }),
    t("give.next"),
  ];
  box.innerHTML = `<p><b>${esc(t("give.ready", { n: num(magnets.length), b: formatBytes(gb * 1e9) }))}</b></p>
    <button class="button primary" data-copy="${esc(magnets.join("\n"))}" data-t="give.copy">${esc(t("give.copy"))}</button>
    <p class="sub">${esc(notes.filter(Boolean).join(" "))}</p>`;
}

async function give(gb, strategy) {
  const turn = ++givingTurn;
  const chosen = chooseTorrents(MAP.celdas, gb, strategy);
  GIVEN = { state: chosen.length ? "loading" : "none", done: 0, of: chosen.length, magnets: [], gb: 0 };
  renderGive();
  const queue = [...chosen];
  const work = async () => {
    while (queue.length && turn === givingTurn) {
      const index = queue.shift();
      const torrent = await getJson(API + "/api/c/map/" + index).catch(() => null);
      if (turn !== givingTurn) return;
      if (/^magnet:\?/.test(torrent?.magnet || "")) {
        GIVEN.magnets.push(torrent.magnet);
        GIVEN.gb += MAP.celdas[index][1];
      }
      GIVEN.done++;
      renderGive();
    }
  };
  await Promise.all(Array.from({ length: MAGNETS_AT_ONCE }, work));
  if (turn !== givingTurn || !chosen.length) return;
  GIVEN.state = GIVEN.magnets.length ? "ready" : "failed";
  renderGive();
}

$("#give-presets").addEventListener("click", (event) => {
  const gb = Number(event.target.dataset.gb);
  if (!gb) return;
  $("#give-unit").value = gb >= 1000 ? "1000" : "1";
  $("#give-amount").value = gb >= 1000 ? gb / 1000 : gb;
});
$("#give-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const gb = Number($("#give-amount").value) * Number($("#give-unit").value);
  if (MAP && gb > 0) give(gb, $("#give-strategy").value);
});
