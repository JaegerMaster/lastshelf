// The Last Shelf · the buttons to get a torrent, and its .torrent file, made here in the browser · SPDX-License-Identifier: AGPL-3.0-or-later
// The catalog gives the "info" part of a torrent. A .torrent is that part, plus the tracker to ask for people.

addTexts({
  en: {
    open_torrent: "Open in your torrent app",
    "torrent.download": "Download .torrent",
    "torrent.copy": "Copy magnet",
    "torrent.loading": "Getting the file…",
    "torrent.missing": "We don’t have this file yet. Use the magnet link instead.",
    "torrent.failed": "That didn’t work. Try again, or use the magnet link.",
  },
  es: {
    open_torrent: "Abrir en tu app de torrents",
    "torrent.download": "Descargar .torrent",
    "torrent.copy": "Copiar magnet",
    "torrent.loading": "Preparando el archivo…",
    "torrent.missing": "Todavía no tenemos este archivo. Usa el enlace magnet.",
    "torrent.failed": "No se pudo. Prueba otra vez o usa el enlace magnet.",
  },
  de: {
    open_torrent: "In deiner Torrent-App öffnen",
    "torrent.download": ".torrent herunterladen",
    "torrent.copy": "Magnet kopieren",
    "torrent.loading": "Datei wird geholt …",
    "torrent.missing": "Diese Datei haben wir noch nicht. Nimm den Magnet-Link.",
    "torrent.failed": "Das hat nicht geklappt. Versuch es noch einmal oder nimm den Magnet-Link.",
  },
  pt: {
    open_torrent: "Abrir no seu app de torrents",
    "torrent.download": "Baixar .torrent",
    "torrent.copy": "Copiar magnet",
    "torrent.loading": "Preparando o arquivo…",
    "torrent.missing": "Ainda não temos este arquivo. Use o link magnet.",
    "torrent.failed": "Não deu certo. Tente de novo ou use o link magnet.",
  },
});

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

function saveFile(blob, name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
}

const torrentName = (ruta) =>
  ruta
    .split("/")
    .pop()
    .replace(/(\.torrent)?$/, ".torrent");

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
    saveFile(await torrentFile(await response.arrayBuffer(), btih, magnet), name);
    status.textContent = "";
  } catch (_) {
    status.textContent = t("torrent.failed");
  } finally {
    button.disabled = false;
  }
}

/** The ways to get this torrent. `kind` is the class of the first button. */
function actionsView(torrent, magnet, kind = "primary") {
  return `<div class="torrent-actions">
      <button class="button small ${kind}" data-btih="${esc(torrent.btih)}" data-magnet="${esc(magnet)}" data-name="${esc(torrentName(torrent.ruta))}" onclick="downloadTorrent(this)">${esc(t("torrent.download"))}</button>
      <button class="button small" data-copy="${esc(magnet)}" data-t="torrent.copy">${esc(t("torrent.copy"))}</button>
      <a href="${esc(magnet)}">${esc(t("open_torrent"))}</a>
      <p class="details" role="status"></p>
    </div>`;
}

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

async function loadBooks(btih) {
  const response = await fetch(`${API}/api/torrent-info?btih=${encodeURIComponent(btih)}`);
  if (!response.ok) return [];
  return booksOf(readBencode(new TextDecoder("latin1").decode(await response.arrayBuffer())));
}
