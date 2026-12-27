// The Last Shelf · setup guides: one tab per system · SPDX-License-Identifier: AGPL-3.0-or-later
const SYSTEMS = ["docker", "windows", "macos-linux"];

function showSystem(id) {
  for (const system of SYSTEMS) $("#guide-" + system).hidden = system !== id;
  for (const link of $("#systems").querySelectorAll("a")) {
    if (link.hash === "#" + id) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }
}
/** The one in the address, or else the one that fits this computer. */
function currentSystem() {
  const asked = location.hash.slice(1);
  if (SYSTEMS.includes(asked)) return asked;
  if (/Windows/.test(navigator.userAgent)) return "windows";
  return /Macintosh|X11/.test(navigator.userAgent) ? "macos-linux" : "docker";
}

$("#systems").addEventListener("click", (e) => {
  const link = e.target.closest("a");
  if (!link || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault(); // the tabs stay where they are, instead of the page jumping to the guide
  history.replaceState(null, "", link.hash);
  showSystem(link.hash.slice(1));
});
window.addEventListener("hashchange", () => showSystem(currentSystem()));

startLanguage();
showSystem(currentSystem());
if (location.hash === "#privacy") $("#privacy").scrollIntoView({ behavior: "instant" }); // the hidden guides moved it
