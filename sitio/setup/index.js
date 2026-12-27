// The Last Shelf · setup guides: one tab per system · SPDX-License-Identifier: AGPL-3.0-or-later
const SYSTEMS = ["docker", "windows", "macos-linux"];

function showSystem(id) {
  for (const system of SYSTEMS) $("#guide-" + system).hidden = system !== id;
  for (const link of $("#systems").querySelectorAll("a")) {
    if (link.hash === "#" + id) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }
}
// shortcut: phones get the Windows one, until there is an app for them
const OWN_SYSTEM = /Macintosh|X11/.test(navigator.userAgent) ? "macos-linux" : "windows";
/** Goes to the guide in the address, such as #docker. */
function goToGuide() {
  const asked = location.hash.slice(1);
  if (!SYSTEMS.includes(asked)) return;
  showSystem(asked);
  $("#guide").scrollIntoView();
}

// this computer's download goes first
$("#download .download-row").before($("#for-" + OWN_SYSTEM));
$(`#for-${OWN_SYSTEM} .button`).classList.add("primary");
$("#download").addEventListener("click", (e) => {
  const link = e.target.closest("a");
  if (link?.hash && link.hash === location.hash) goToGuide(); // the address doesn't change, so it would do nothing
});

$("#systems").addEventListener("click", (e) => {
  const link = e.target.closest("a");
  if (!link || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault(); // the tabs stay where they are, instead of the page jumping to the guide
  history.replaceState(null, "", link.hash);
  showSystem(link.hash.slice(1));
});
window.addEventListener("hashchange", goToGuide);

startLanguage();
showSystem(OWN_SYSTEM);
goToGuide();
// the guides that are hidden now moved them
if (["#privacy", "#download"].includes(location.hash)) $(location.hash).scrollIntoView({ behavior: "instant" });
