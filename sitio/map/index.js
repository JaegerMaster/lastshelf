// The Last Shelf · torrent map: loads the data and starts the page · SPDX-License-Identifier: AGPL-3.0-or-later
// library.js draws the bookcases, panel.js the details of a torrent and charts.js the numbers below.

const getJson = async (url) => {
  const response = await fetch(url);
  if (!response.ok) throw new Error("error " + response.status);
  return response.json();
};
// the content above a section grows when its data arrives, so the page has to go to its #section again
function keepPlace() {
  if (["#shelf", "#time", "#urgent", "#give"].includes(location.hash))
    $(location.hash).scrollIntoView({ behavior: "instant" });
}

/** The app links here with your torrent in the address (#t=<btih>): open it. */
async function openMyTorrent() {
  if (!/^[0-9a-f]{40}$/.test(MY_PIECES.btih)) return;
  const torrent = await getJson(API + "/api/c/map/b/" + MY_PIECES.btih);
  if (!(torrent.indice >= 0)) return;
  if (MY_PIECES.ranges.length) MY_INDEX = torrent.indice;
  $("#library").scrollIntoView({ block: "center" });
  openPanel(torrent.indice, torrent);
}

async function loadMap() {
  try {
    openLibrary(await getJson(API + "/api/c/map"));
  } catch (_) {
    $("#loading").textContent = t("offline");
    return;
  }
  renderUrgent();
  $("#give-submit").disabled = false;
  keepPlace();
  await openMyTorrent().catch(() => {}); // it may no longer be in the map
}
async function loadDays() {
  PRESERVATION = await getJson(API + "/api/preservation").catch(() => null);
  renderDays();
  keepPlace();
}
async function loadCollections() {
  COLLECTIONS = await getJson("../collections.json").catch(() => null);
  renderCollections();
  keepPlace();
}

$("#more-collections").addEventListener("click", () => {
  SHOW_ALL = !SHOW_ALL;
  renderCollections();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closePanel();
});
window.addEventListener("resize", () => {
  if (PRESERVATION) renderDays();
});

startLibrary();
startLanguage(() => {
  if (MAP) {
    renderLibrary();
    renderUrgent();
  }
  if (PRESERVATION) renderDays();
  renderCollections();
  renderGive();
});
loadMap();
loadDays();
loadCollections();
