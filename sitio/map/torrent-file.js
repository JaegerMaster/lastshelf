// The Last Shelf · torrent map: the .torrent file of a torrent, made here in the browser · SPDX-License-Identifier: AGPL-3.0-or-later
// The catalog gives the "info" part of a torrent. A .torrent is that part, plus the tracker to ask for people.

/** The bytes of the .torrent. Fails if `info` is not the one of this torrent: its id is the SHA-1 of it. */
async function torrentFile(info, btih, magnet) {
  const hash = new Uint8Array(await crypto.subtle.digest("SHA-1", info));
  const id = [...hash].map((byte) => byte.toString(16).padStart(2, "0")).join("");
  if (id !== btih.toLowerCase()) throw new Error("this is not the data of that torrent");
  const tracker = new URLSearchParams(magnet.split("?")[1]).get("tr");
  const bytes = new TextEncoder().encode(tracker || "");
  const announce = tracker ? ["8:announce", `${bytes.length}:`, bytes] : [];
  return new Blob(["d", ...announce, "4:info", info, "e"], { type: "application/x-bittorrent" });
}

async function downloadTorrent(button) {
  const { btih, magnet, name } = button.dataset;
  const status = button.closest(".torrent-actions").querySelector("[role=status]");
  button.disabled = true;
  status.textContent = t("torrent.loading");
  try {
    const response = await fetch(`${API}/api/torrent-info?btih=${encodeURIComponent(btih)}`);
    if (response.status === 404) {
      status.textContent = t("torrent.missing");
      return;
    }
    if (!response.ok) throw new Error(response.status);
    const link = document.createElement("a");
    link.href = URL.createObjectURL(await torrentFile(await response.arrayBuffer(), btih, magnet));
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    status.textContent = "";
  } catch (_) {
    status.textContent = t("torrent.failed");
  } finally {
    button.disabled = false;
  }
}
