// The Last Shelf · search · SPDX-License-Identifier: AGPL-3.0-or-later
let RESULTS = null,
  BOOK = null,
  searchTurn = 0,
  bookTurn = 0,
  ERROR = "";
const languageName = (c) => {
  try {
    return new Intl.DisplayNames([LANG], { type: "language" }).of(c);
  } catch (_) {
    return c;
  }
};
const coverHtml = (l) =>
  `<div class="cover"><span>${esc(l.extension || "")}</span><img loading="lazy" alt="" src="${API}/api/cover/${esc(l.md5)}"></div>`;
const bookFacts = (l) =>
  [
    l.anio,
    (l.idiomas || "").split(",").filter(Boolean).map(languageName).join(", "),
    (l.extension || "").toUpperCase(),
    l.tamano ? formatBytes(l.tamano) : "",
  ]
    .filter(Boolean)
    .map(esc);
document.addEventListener(
  "error",
  (e) => {
    if (e.target.tagName === "IMG" && e.target.closest(".cover")) e.target.remove();
  },
  true,
);
// the search goes in the # of the address: it can be shared and never reaches the logs of the site
const params = () => new URLSearchParams(location.hash.slice(1));
function go(changes, replace) {
  const p = params();
  for (const [k, v] of Object.entries(changes)) v ? p.set(k, v) : p.delete(k);
  const u = "#" + p;
  if (replace) {
    history.replaceState(null, "", u);
    readAddress();
  } else location.hash = u;
}
let lastSearch = null;
async function readAddress() {
  const p = params(),
    md5 = p.get("b") || "";
  p.delete("b");
  const query = p.toString();
  if (query !== lastSearch) {
    lastSearch = query;
    $("#q").value = p.get("q") || "";
    search(p);
  }
  if (/^[0-9a-f]{32}$/.test(md5)) {
    if (!BOOK || BOOK.md5 !== md5 || !$("#book-dialog").open) openBook(md5);
  } else {
    bookTurn++;
    if ($("#book-dialog").open) $("#book-dialog").close();
  }
}
// full-screen check that you are a person (Cloudflare Turnstile), before searching
const SITE_KEY = "0x4AAAAAAG24B-M0Qhsy2Wnm";
let PASS = "";
try {
  PASS = sessionStorage.getItem("pase") || "";
} catch (_) {}
let gateOpen = null,
  widgetId = null;
function loadTurnstile() {
  return window.turnstile
    ? Promise.resolve()
    : new Promise((ok, no) => {
        const s = document.createElement("script");
        s.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
        s.onload = ok;
        s.onerror = () => {
          s.remove();
          no();
        };
        document.head.append(s);
      });
}
function gate() {
  return (gateOpen ||= new Promise((done) => {
    const fail = () => {
      $("#gate-error").textContent = t("human.error");
      $("#gate-error").hidden = $("#gate-retry").hidden = false;
    };
    const open = async () => {
      $("#gate-error").hidden = $("#gate-retry").hidden = true;
      $("#gate").hidden = false;
      try {
        await loadTurnstile();
        if (widgetId !== null) {
          turnstile.remove(widgetId);
          widgetId = null;
        }
        widgetId = turnstile.render("#turnstile", {
          sitekey: SITE_KEY,
          theme: "auto",
          language: LANG,
          "error-callback": () => {
            fail();
            return true;
          },
          callback: async (token) => {
            try {
              const x = await fetch(API + "/api/human", { method: "POST", body: JSON.stringify({ token }) });
              if (!x.ok) throw 0;
              PASS = (await x.json()).pass;
              try {
                sessionStorage.setItem("pase", PASS);
              } catch (_) {}
              $("#gate").hidden = true;
              gateOpen = null;
              done();
            } catch (_) {
              fail();
            }
          },
        });
      } catch (_) {
        fail();
      }
    };
    $("#gate-retry").onclick = open;
    open();
  }));
}
async function requestSearch(u) {
  for (let i = 0; ; i++) {
    const x = await fetch(API + "/api/search?" + u + (PASS ? "&pase=" + encodeURIComponent(PASS) : ""));
    if (x.status === 403 && i < 2) {
      await gate();
      continue;
    }
    if (!x.ok) throw new Error(x.status === 429 ? "too_many" : "offline");
    return x.json();
  }
}
async function request(r) {
  const x = await fetch(API + r);
  if (!x.ok) throw new Error(x.status === 429 ? "too_many" : "offline");
  return x.json();
}
async function search(p) {
  const v = ++searchTurn;
  RESULTS = null;
  ERROR = "";
  document.body.classList.toggle("has-query", !!(p.get("q") || "").trim());
  if (!(p.get("q") || "").trim()) return render();
  $("#pages").hidden = true;
  $("#filters").hidden = true;
  $("#results").innerHTML = `<div class="empty">${esc(t("searching"))}</div>`;
  const u = new URLSearchParams({
    q: p.get("q").trim(),
    pagina: p.get("p") || 1,
    orden: p.get("o") || "relevancia",
  });
  if (p.get("i")) u.set("idioma", p.get("i"));
  if (p.get("f")) u.set("formato", p.get("f"));
  let d = null,
    er = "";
  try {
    d = await requestSearch(u);
  } catch (e) {
    er = T.en[e.message] ? e.message : "offline";
  }
  if (v !== searchTurn) return;
  RESULTS = d;
  ERROR = er;
  render();
}
function fillSelect(sel, values, allLabel, current, labelOf) {
  const xs = (values || []).filter((x) => x[0] !== "?").slice(0, 30);
  if (current && !xs.some((x) => x[0] === current)) xs.unshift([current, 0]);
  sel.innerHTML =
    `<option value="">${esc(allLabel)}</option>` +
    xs.map(([k]) => `<option value="${esc(k)}">${esc(labelOf(k))}</option>`).join("");
  sel.value = current || "";
  sel.setAttribute("aria-label", allLabel);
}
function render() {
  const p = params();
  document.body.classList.toggle("has-query", !!(p.get("q") || "").trim());
  if (!RESULTS) {
    $("#filters").hidden = $("#pages").hidden = true;
    $("#results").innerHTML = ERROR ? `<div class="empty">${esc(t(ERROR))}</div>` : "";
    return;
  }
  $("#filters").hidden = false;
  $("#clear-filters").hidden = !(p.get("i") || p.get("f"));
  $("#count").textContent =
    RESULTS.coincidencias > RESULTS.total
      ? t("results", {
          n: num(RESULTS.coincidencias) + (RESULTS.more || RESULTS.coincidencias >= 1e6 ? "+" : ""),
        }) +
        " · " +
        t("showing", { n: num(RESULTS.total) })
      : t(RESULTS.tope ? "results_more" : "results", { n: num(RESULTS.total) });
  const f = RESULTS.facetas || {};
  fillSelect($("#language-filter"), f.idioma, t("language"), p.get("i"), languageName);
  fillSelect($("#format-filter"), f.formato, t("format"), p.get("f"), (x) => x.toUpperCase());
  $("#sort").value = p.get("o") || "relevancia";
  $("#results").innerHTML = RESULTS.resultados.length
    ? '<div class="results-grid">' +
      RESULTS.resultados
        .map(
          (l) =>
            `<button class="result" data-md5="${esc(l.md5)}">${coverHtml(l)}<div class="info"><b>${esc(l.titulo || t("untitled"))}</b><span class="author">${esc(l.autor)}</span><span class="meta">${bookFacts(l).join(" · ")}</span>${l.en_torrent ? "" : `<span class="unavailable">${esc(t("no_torrent"))}</span>`}</div></button>`,
        )
        .join("") +
      "</div>"
    : `<div class="empty">${esc(t("nothing"))}</div>`;
  const a = RESULTS.pagina || 1,
    b = Math.max(1, Math.ceil(RESULTS.total / (RESULTS.por_pagina || 25)));
  $("#pages").hidden = b < 2;
  $("#page-number").textContent = t("page", { a: num(a), b: num(b) });
  $("#previous").disabled = a <= 1;
  $("#next").disabled = a >= b;
}
async function openBook(md5) {
  const v = ++bookTurn;
  BOOK = { md5, loading: true };
  renderBook();
  if (!$("#book-dialog").open) $("#book-dialog").showModal();
  let d;
  try {
    d = await request("/api/book/" + md5);
  } catch (e) {
    d = { md5, error: T.en[e.message] ? e.message : "offline" };
  }
  if (v === bookTurn) {
    BOOK = d;
    renderBook();
  }
}
function renderBook() {
  const l = BOOK;
  if (!l) return;
  $("#close-dialog").setAttribute("aria-label", t("close"));
  if (l.loading || l.error) {
    $("#details").innerHTML = `<h2 id="book-title" class="empty">${esc(t(l.error || "searching"))}</h2>`;
    return;
  }
  const ts = (l.torrents || []).filter((x) => !x.obsoleto),
    ds = (l.detalles || {}).stripped_description_best;
  const sharedBy = (s) =>
    s == null || s < 0
      ? t("shared_by.unknown")
      : s === 0
        ? t("shared_by.0")
        : s === 1
          ? t("shared_by.1")
          : t("shared_by.many", { n: num(s) });
  const color = (s) => (s == null || s < 0 ? "" : s <= 1 ? "bad" : s <= 10 ? "warn" : "good");
  const is = [
      ...new Set(
        String(l.isbn13 || "")
          .split(/[,|;\s]+/)
          .filter(Boolean),
      ),
    ],
    isbn = is.length ? "ISBN " + esc(is[0]) + (is.length > 1 ? ` +${is.length - 1}` : "") : "";
  const chips = [...bookFacts(l), esc(l.editorial), isbn].filter(Boolean);
  $("#details").innerHTML =
    `<div class="book-card">${coverHtml(l)}<div><h2 id="book-title">${esc(l.titulo || t("untitled"))}</h2><p class="byline">${esc(l.autor)}</p></div><div class="chips">${chips.map((x) => `<span>${x}</span>`).join("")}</div></div>
    ${ds ? `<p class="desc clamped" id="desc">${esc(ds)}</p><button class="link" id="more">${esc(t("more"))}</button>` : ""}
    ${
      ts.length
        ? `<h3>${esc(t("where"))}</h3>` +
          ts
            .map((x) => {
              const r = String(x.ruta || "")
                .split("/")
                .pop();
              return `<div class="torrent"><i class="${color(x.seeders)}"></i><div><b>${esc(sharedBy(x.seeders))}</b><small title="${esc(r)}">Torrent · ${formatBytes(x.tamano)} · ${esc(r.replace(/\.torrent$/, "").replace(/annas_archive_(data|meta)__aacid__/, ""))}</small></div>${/^[0-9a-f]{40}$/.test(x.btih || "") ? `<a href="../map/#t=${x.btih}">${esc(t("see_map"))} →</a>` : ""}</div>`;
            })
            .join("") +
          `<h3>${esc(t("how"))}</h3><ol class="steps"><li>${esc(t("how.1"))}</li><li>${esc(t("how.2"))}</li><li>${esc(t("how.3"))}</li></ol><div class="actions"><a class="button primary" href="../#download">${esc(t("get_app"))}</a><button class="button" id="copy-code">${esc(t("copy"))}</button></div>`
        : `<p class="notice">${esc(t("unavailable"))}</p>`
    }`;
  const de = $("#desc");
  if (de && de.scrollHeight <= de.clientHeight + 2) $("#more").remove();
}
$("#ideas").addEventListener("click", (e) => {
  if (e.target.tagName === "BUTTON") go({ q: e.target.textContent });
});
$("#details").addEventListener("click", (e) => {
  if (e.target.id === "more")
    e.target.textContent = t($("#desc").classList.toggle("clamped") ? "more" : "less");
});
$("#search-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $("#q").value.trim();
  if (!q) return;
  lastSearch = null;
  const before = location.hash;
  go({ q, p: "", b: "" });
  if (location.hash === before) readAddress();
});
$("#clear-filters").addEventListener("click", () => go({ i: "", f: "", p: "" }));
$("#language-filter").addEventListener("change", (e) => go({ i: e.target.value, p: "" }));
$("#format-filter").addEventListener("change", (e) => go({ f: e.target.value, p: "" }));
$("#sort").addEventListener("change", (e) =>
  go({ o: e.target.value === "relevancia" ? "" : e.target.value, p: "" }),
);
$("#previous").addEventListener("click", () => {
  go({ p: RESULTS.pagina > 2 ? RESULTS.pagina - 1 : "" });
  scrollTo(0, 0);
});
$("#next").addEventListener("click", () => {
  go({ p: RESULTS.pagina + 1 });
  scrollTo(0, 0);
});
$("#results").addEventListener("click", (e) => {
  const b = e.target.closest("[data-md5]");
  if (b) go({ b: b.dataset.md5 });
});
$("#close-dialog").addEventListener("click", () => $("#book-dialog").close());
$("#book-dialog").addEventListener("click", (e) => {
  if (e.target === $("#book-dialog")) $("#book-dialog").close();
});
$("#book-dialog").addEventListener("close", () => {
  if (params().get("b")) go({ b: "" }, true);
});
$("#details").addEventListener("click", async (e) => {
  if (e.target.id !== "copy-code") return;
  try {
    await navigator.clipboard.writeText(BOOK.md5);
    e.target.textContent = t("copied");
  } catch (_) {
    e.target.textContent = BOOK.md5;
  }
});
$("#close-dialog").innerHTML = CLOSE_ICON;
startLanguage(() => {
  $("#q").placeholder = t("placeholder");
  $("#q").setAttribute("aria-label", t("placeholder"));
  $("#sort").setAttribute("aria-label", t("sort.best"));
  if (RESULTS || ERROR) render();
  if ($("#book-dialog").open) renderBook();
});
addEventListener("hashchange", readAddress);
(async () => {
  if (!PASS) {
    try {
      if ((await (await fetch(API + "/api/human")).json()).required) await gate();
    } catch (_) {}
  }
  readAddress();
})();
