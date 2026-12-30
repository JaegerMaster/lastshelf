/* The Last Shelf · shared by every page of the site · SPDX-License-Identifier: AGPL-3.0-or-later
   Load it as the first thing in <body>: it writes the header there, and the footer once the page is read.
   Each page adds its texts with addTexts({en, es, de, pt}) and starts with startLanguage(repaint).
   English can also live in the HTML: data-t (text) and data-h (html) are read from there.
   The catalog (API) names its fields in Spanish, so names like apodo or fecha after a dot come from it. */
const BASE = document.currentScript.getAttribute("src").replace(/site\.js.*/, "") || "./";
// Only the real catalog, or one running on this same computer (for development): never an address taken from a link.
const API = ((q) =>
  q && /^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(q) ? q : "https://catalog.thelastshelf.org")(
  new URLSearchParams(location.search).get("api"),
);
const REPO = "https://git.thelastshelf.org/thelastshelf/lastshelf";

const T = {
  en: { copy: "Copy", copied: "Copied" },
  es: {
    "nav.find": "Buscar libro",
    "nav.preserve": "Preservar",
    "nav.donate": "Donar dinero",
    copy: "Copiar",
    copied: "Copiado",
    "nav.search": "Buscar",
    "nav.map": "Mapa",
    "nav.community": "Comunidad",
    "nav.guardians": "Guardianes",
    "nav.news": "Noticias",
    "nav.source": "Código fuente",
    "nav.contact": "Contacto",
    "footer.notice":
      "The Last Shelf es un proyecto independiente, sin relación con Anna's Archive, Library Genesis, Z-Library, Sci-Hub ni ninguna otra biblioteca. No aloja libros. Cada quien baja y comparte por BitTorrent bajo su propia responsabilidad.",
    "footer.thanks": "Gracias a esas bibliotecas y a toda la gente que comparte.",
  },
  de: {
    "nav.find": "Finden",
    "nav.preserve": "Bewahren",
    "nav.donate": "Geld spenden",
    copy: "Kopieren",
    copied: "Kopiert",
    "nav.search": "Suche",
    "nav.map": "Karte",
    "nav.community": "Community",
    "nav.guardians": "Hüter",
    "nav.news": "Neuigkeiten",
    "nav.source": "Quellcode",
    "nav.contact": "Kontakt",
    "footer.notice":
      "The Last Shelf ist ein unabhängiges Projekt und gehört nicht zu Anna's Archive, Library Genesis, Z-Library, Sci-Hub oder einer anderen Bibliothek. Hier liegen keine Bücher. Alle laden und teilen über BitTorrent auf eigene Verantwortung.",
    "footer.thanks": "Danke an diese Bibliotheken und an alle, die teilen.",
  },
  pt: {
    "nav.find": "Achar livro",
    "nav.preserve": "Preservar",
    "nav.donate": "Doar dinheiro",
    copy: "Copiar",
    copied: "Copiado",
    "nav.search": "Buscar",
    "nav.map": "Mapa",
    "nav.community": "Comunidade",
    "nav.guardians": "Guardiões",
    "nav.news": "Notícias",
    "nav.source": "Código-fonte",
    "nav.contact": "Contato",
    "footer.notice":
      "The Last Shelf é um projeto independente, sem relação com Anna's Archive, Library Genesis, Z-Library, Sci-Hub ou qualquer outra biblioteca. Não hospeda livros. Cada um baixa e compartilha por BitTorrent sob sua própria responsabilidade.",
    "footer.thanks": "Obrigado a essas bibliotecas e a todas as pessoas que compartilham.",
  },
};
let LANG = "en",
  onLanguageChange = () => {};
const $ = (s) => document.querySelector(s);
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const t = (k, v) => {
  let s = T[LANG][k] ?? T.en[k] ?? k;
  for (const [a, b] of Object.entries(v || {})) s = s.split("{" + a + "}").join(b);
  return s;
};
const getJson = async (url) => {
  const response = await fetch(url);
  if (!response.ok) throw new Error("error " + response.status);
  return response.json();
};
const CLOSE_ICON = `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M3 3l10 10M13 3L3 13"/></svg>`;
const num = (x) => Number(x || 0).toLocaleString(LANG);
const formatBytes = (b) => {
  b = +b || 0;
  const u = ["B", "KB", "MB", "GB", "TB", "PB"];
  let i = 0;
  while (b >= 1000 && i < 5) {
    b /= 1000;
    i++;
  }
  return b.toFixed(i > 4 ? 2 : b < 10 && i > 1 ? 1 : 0) + " " + u[i];
};
/** Adds the texts of a page: {en: {key: text}, es: …}. */
function addTexts(d) {
  for (const l in d) Object.assign(T[l], d[l]);
}
function setLanguage(l) {
  LANG = T[l] ? l : "en";
  document.documentElement.lang = LANG;
  $("#language-code").textContent = LANG.toUpperCase();
  document
    .querySelectorAll("#language button")
    .forEach((b) =>
      b.lang === LANG ? b.setAttribute("aria-current", "true") : b.removeAttribute("aria-current"),
    );
  document.querySelectorAll("[data-t]").forEach((e) => {
    T.en[e.dataset.t] ??= e.textContent;
    e.textContent = t(e.dataset.t);
  });
  document.querySelectorAll("[data-h]").forEach((e) => {
    T.en[e.dataset.h] ??= e.innerHTML;
    e.innerHTML = t(e.dataset.h);
  });
  try {
    localStorage.setItem("idioma", LANG);
  } catch (_) {}
  onLanguageChange();
}
function startLanguage(repaint) {
  onLanguageChange = repaint || onLanguageChange;
  document.body.insertAdjacentHTML(
    "beforeend",
    `<footer class="footer"><div class="wrap">
    <p><span data-t="footer.notice">The Last Shelf is an independent project, not affiliated with Anna's Archive, Library Genesis, Z-Library, Sci-Hub or any other library. It hosts no books. Everyone downloads and shares over BitTorrent at their own responsibility.</span>
    <span data-t="footer.thanks">Thanks to those libraries and to everyone who shares.</span></p>
    <nav aria-label="Footer"><a href="${BASE}news/" data-t="nav.news">News</a><a href="${BASE}guardians/" data-t="nav.guardians">Guardians</a><a href="${BASE}#support" data-t="nav.donate">Donate money</a>
    <a href="${REPO}" data-t="nav.source">Source code</a><a href="mailto:thelastshelf@qrypty.com" data-t="nav.contact">Contact</a></nav></div></footer>`,
  );
  const menu = $("#language"),
    close = () => {
      menu.open = false;
    };
  menu.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (b) {
      close();
      menu.firstElementChild.focus();
      setLanguage(b.lang);
    }
  });
  document.addEventListener("click", (e) => {
    if (!menu.contains(e.target)) close();
  });
  menu.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && menu.open) {
      close();
      menu.firstElementChild.focus();
    }
  });
  let saved = null;
  try {
    saved = localStorage.getItem("idioma");
  } catch (_) {}
  setLanguage(saved || (navigator.language || "en").slice(0, 2));
}

document.currentScript.insertAdjacentHTML(
  "afterend",
  `<header class="topbar"><div class="wrap">
  <a class="brand" href="${BASE}"><img src="${BASE}icons/logo.svg" alt="">The Last Shelf</a>
  <nav class="menu" aria-label="Main"><a href="${BASE}search/" data-t="nav.find">Find</a><a href="${BASE}preserve/" data-t="nav.preserve">Preserve</a>
    <a href="${BASE}map/" data-t="nav.map">Map</a><a href="${BASE}community/" data-t="nav.community">Community</a><a href="${BASE}guardians/" data-t="nav.guardians">Guardians</a><a href="${BASE}setup/" data-t="nav.app">App</a></nav>
  <details class="language" id="language"><summary aria-label="Language"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3Z"/></svg><span id="language-code">EN</span><svg class="arrow" viewBox="0 0 12 8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M1 1.5l5 5 5-5"/></svg></summary>
    <div class="options"><button lang="en">English</button><button lang="de">Deutsch</button><button lang="es">Español</button><button lang="pt">Português</button></div></details>
</div></header>`,
);
document.querySelectorAll(".menu a").forEach((a) => {
  if (!a.hash && a.pathname === location.pathname) a.setAttribute("aria-current", "page");
});
// links glide only once the page is there: on the way in, it would miss the #section because the page still grows
addEventListener("load", () => document.documentElement.classList.add("loaded"));
/* A select opens the same menu as the language. The select itself stays, with its value, label and events.
   Touch screens keep their own picker. */
let selectMenu = null,
  menuWasOpen = false;
function openSelect(select, focusVisible) {
  const menu = document.createElement("div"),
    box = select.getBoundingClientRect(),
    below = innerHeight - box.bottom - 14,
    above = box.top - 14;
  menu.className = "options";
  menu.popover = "auto";
  menu.setAttribute("role", "listbox");
  menu.innerHTML = [...select.options]
    .map(
      (o, i) =>
        `<button type="button" role="option" tabindex="-1" data-index="${i}" aria-selected="${o.selected}">${esc(o.text)}</button>`,
    )
    .join("");
  select.after(menu); // beside it: anything outside an open dialog can't be clicked
  selectMenu = menu;
  menu.addEventListener("toggle", (e) => {
    if (e.newState === "closed") menu.remove();
  });
  menu.addEventListener("click", (e) => {
    const option = e.target.closest("button");
    if (!option) return;
    const changed = select.selectedIndex !== +option.dataset.index;
    select.selectedIndex = +option.dataset.index;
    menu.remove();
    select.focus({ focusVisible: !e.detail }); // the focus ring is only for the keyboard
    if (changed)
      for (const type of ["input", "change"]) select.dispatchEvent(new Event(type, { bubbles: true }));
  });
  menu.addEventListener("keydown", (e) => {
    const all = [...menu.children],
      at = all.indexOf(document.activeElement),
      starts = (b) => b.textContent.toLowerCase().startsWith(e.key.toLowerCase());
    if (e.key === "Tab") {
      menu.remove();
      select.focus();
      return;
    }
    const next = {
      ArrowDown: all[at + 1],
      ArrowUp: all[at - 1],
      Home: all[0],
      End: all.at(-1),
    };
    if (e.key in next) e.preventDefault();
    const to = next[e.key] || (/^\S$/.test(e.key) && [...all.slice(at + 1), ...all].find(starts));
    if (to) to.focus();
  });
  menu.style.minWidth = box.width + "px";
  menu.style.maxHeight = Math.min(360, below >= 200 ? below : Math.max(below, above)) + "px";
  menu.showPopover();
  const { width, height } = menu.getBoundingClientRect();
  menu.style.left = Math.max(8, Math.min(box.left, document.documentElement.clientWidth - width - 8)) + "px";
  menu.style.top = (height <= below || below >= above ? box.bottom + 6 : box.top - height - 6) + "px";
  (menu.children[select.selectedIndex] || menu.firstElementChild)?.focus({ focusVisible });
}
const ownMenu = (e) => e.target.tagName === "SELECT" && !matchMedia("(pointer: coarse)").matches;
document.addEventListener("mousedown", (e) => {
  if (!ownMenu(e) || e.button) return;
  e.preventDefault();
  menuWasOpen = !!selectMenu?.isConnected; // this same click closes it
});
document.addEventListener("click", (e) => {
  if (ownMenu(e) && e.detail && !menuWasOpen) openSelect(e.target, false);
});
document.addEventListener("keydown", (e) => {
  if (!ownMenu(e) || !["Enter", " ", "ArrowDown", "ArrowUp"].includes(e.key)) return;
  e.preventDefault();
  openSelect(e.target, true);
});
// it does not follow the page
document.addEventListener("scroll", (e) => e.target !== selectMenu && selectMenu?.remove(), true);
addEventListener("resize", () => selectMenu?.remove());
// copies what the button says, or the command beside it
document.addEventListener("click", async (e) => {
  const button = e.target.closest("[data-copy]");
  if (!button) return;
  await navigator.clipboard.writeText(
    button.dataset.copy || button.parentElement.querySelector("code").textContent,
  );
  button.textContent = t("copied");
  setTimeout(() => (button.textContent = t(button.dataset.t || "copy")), 1800);
});
