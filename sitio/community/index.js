// The Last Shelf · community: session, pages and actions · SPDX-License-Identifier: AGPL-3.0-or-later

/* ---------------------------------------------------------------- storage, server and session */

const storage = {
  // it can be blocked: then you just aren't remembered
  get(key) {
    try {
      return localStorage.getItem(key);
    } catch (_) {
      return null;
    }
  },
  set(key, value) {
    try {
      if (value) localStorage.setItem(key, value);
      else localStorage.removeItem(key);
    } catch (_) {}
  },
};

let ME = null; // your account, or null if you are only reading
let TOKEN = storage.get("tls_token") || "";

async function api(path, body) {
  const headers = {};
  if (TOKEN) headers["X-Community-Token"] = TOKEN;
  if (body) headers["Content-Type"] = "application/json";
  const response = await fetch(API + path, {
    method: body ? "POST" : "GET",
    headers,
    body: body && JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "error " + response.status);
  return data;
}

/** Proof of work to create a nickname (1-2 s): it makes bots expensive. */
async function solveChallenge(challenge, bits) {
  const encoder = new TextEncoder();
  for (let nonce = 0; ; nonce++) {
    const h = new Uint8Array(await crypto.subtle.digest("SHA-256", encoder.encode(challenge + ":" + nonce)));
    if (((h[0] << 24) | (h[1] << 16) | (h[2] << 8) | h[3]) >>> (32 - bits) === 0) return nonce;
  }
}

async function loadSession() {
  ME = null;
  if (!TOKEN) return;
  try {
    ME = await api("/api/c/me");
  } catch (e) {
    if (/sign in/.test(e.message)) setToken(""); // that token no longer exists
  }
}
function setToken(token) {
  TOKEN = token;
  storage.set("tls_token", token);
}
async function changeSession(token, showToken = false) {
  setToken(token);
  await loadSession();
  await Promise.all([renderAccount(showToken), renderPage()]);
}

/* ---------------------------------------------------------------- account, notices and questions */

async function renderAccount(showToken = false) {
  let unread = 0;
  if (ME) {
    const since = Number(storage.get("tls_avisos")) || 0;
    unread = await api("/api/c/notices?desde=" + since).then(
      (d) => d.avisos.length,
      () => 0,
    );
  }
  const button = $("#account-button");
  button.innerHTML = accountButtonView(unread);
  button.classList.toggle("signed-in", Boolean(ME));
  const dialog = $("#account-dialog");
  dialog.innerHTML = ME ? accountView(unread, TOKEN, showToken) : joinView();
  if (dialog.open) dialog.querySelector("[autofocus]").focus(); // what had the focus is gone
}

let toastTimer;
function toast(message) {
  const box = $("#toast");
  box.textContent = message;
  box.hidePopover();
  box.showPopover(); // again, so it is on top of a dialog that opened later
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.hidePopover(), 3000);
}

/** Asks in a dialog. Resolves to what was written ("" if there is nothing to write), or null if cancelled. */
function ask(options) {
  const dialog = $("#question-dialog");
  dialog.innerHTML = questionView(options);
  dialog.returnValue = "";
  dialog.showModal();
  return new Promise((resolve) => {
    const onClose = () =>
      resolve(dialog.returnValue === "yes" ? (dialog.querySelector("textarea")?.value.trim() ?? "") : null);
    dialog.addEventListener("close", onClose, { once: true });
  });
}

/* ---------------------------------------------------------------- pages: #/  #/c/help  #/t/12  #/book/<md5>  #/notices */

const PAGES = {
  async list(category) {
    const [data, totals] = await Promise.all([
      api("/api/c/threads" + (category ? "?cat=" + category : "")),
      category ? null : api("/api/c/recent").catch(() => null),
    ]);
    return { category, html: listView(category, data.hilos, totals) };
  },
  async thread(id) {
    const data = await api("/api/c/thread/" + id);
    return { category: data.hilo.categoria, html: threadView(data.hilo, data.comentarios) };
  },
  async book(md5) {
    const [data, book] = await Promise.all([
      api("/api/c/book/" + md5),
      api("/api/book/" + md5).catch(() => null),
    ]);
    return { html: bookView(md5, book, data) };
  },
  async notices() {
    if (!ME) return { html: joinPrompt() };
    const data = await api("/api/c/notices?desde=0");
    storage.set("tls_avisos", String(Math.floor(Date.now() / 1000)));
    renderAccount();
    return { html: noticesView(data.avisos) };
  },
};

function currentPage() {
  const [page, value = ""] = location.hash.replace(/^#\/?/, "").split("/");
  if (page === "notices") return ["notices"];
  if (page === "t" && Number(value)) return ["thread", Number(value)];
  if (page === "book" && /^[0-9a-f]{32}$/i.test(value)) return ["book", value.toLowerCase()];
  return ["list", page === "c" && CATEGORIES.includes(value) ? value : ""];
}

let lastRender = 0;
async function renderPage() {
  const thisRender = ++lastRender;
  const [page, value] = currentPage();
  let view;
  try {
    view = await PAGES[page](value);
  } catch (e) {
    view = { html: `<p class="empty">${esc(e.message)}</p>` };
  }
  if (thisRender !== lastRender) return; // you already went to another page
  $("#categories").innerHTML = categoriesView(view.category);
  $("#view").innerHTML = view.html;
}

/* ---------------------------------------------------------------- actions: <button data-action="…"> */

const commentOf = (element) => element.closest(".comment");
const commentId = (element) => Number(commentOf(element).dataset.id);

function openEditor(comment, options) {
  const slot = comment.querySelector(".editor-slot");
  slot.innerHTML = editor({ ...options, cancel: true });
  const field = slot.querySelector("textarea");
  field.focus();
  field.setSelectionRange(field.value.length, field.value.length);
}

const ACTIONS = {
  account: () => $("#account-dialog").showModal(),
  close: (button) => button.closest("dialog").close(),

  cancel(button) {
    const comment = commentOf(button);
    comment.classList.remove("editing");
    comment.querySelector(".editor-slot").innerHTML = "";
  },
  reply: (button) => openEditor(commentOf(button), { form: "comment", submit: t("reply") }),
  edit(button) {
    const comment = commentOf(button);
    comment.classList.add("editing"); // the text gives its place to the box
    const text = comment.querySelector(".body").textContent;
    openEditor(comment, { form: "edit", submit: t("save"), text });
  },
  async remove(button) {
    const answer = await ask({ title: t("delete.p"), submit: t("delete"), danger: true });
    if (answer === null) return;
    await api("/api/c/delete", { id: commentId(button) });
    await renderPage();
  },
  async report(button) {
    const reason = await ask({ title: t("report.p"), submit: t("report"), withText: true });
    if (reason === null) return;
    await api("/api/c/flag", { id: commentId(button), motivo: reason });
    toast(t("thanks"));
  },
  async vote(button) {
    if (!ME) return ACTIONS.account();
    const isOn = (b) => b.getAttribute("aria-pressed") === "true";
    const buttons = [...button.parentElement.querySelectorAll('[data-action="vote"]')];
    const before = Number(buttons.find(isOn)?.dataset.value || 0);
    const value = isOn(button) ? 0 : Number(button.dataset.value);
    await api("/api/c/vote", { id: commentId(button), valor: value });
    // only this comment changes: drawing the page again would throw away a reply you are writing
    for (const b of buttons) b.setAttribute("aria-pressed", Number(b.dataset.value) === value);
    const votes = button.parentElement.querySelector(".votes");
    votes.dataset.total = Number(votes.dataset.total) + value - before;
    votes.textContent = num(votes.dataset.total);
  },
  async reportBook(button) {
    const { type } = button.dataset;
    let note = "";
    if (["bad_metadata", "wrong_book"].includes(type)) {
      note = await ask({ title: t("report.note"), submit: t("report"), withText: true });
      if (note === null) return;
    }
    await api("/api/c/report", { md5: currentPage()[1], tipo: type, nota: note });
    toast(t("thanks"));
    await renderPage();
  },

  async copyToken() {
    await navigator.clipboard.writeText(TOKEN);
    toast(t("copied"));
  },
  async signOut() {
    $("#account-dialog").close();
    await changeSession("");
  },
  async deleteAccount() {
    const answer = await ask({ title: t("delete_account.p"), submit: t("delete_account"), danger: true });
    if (answer === null) return;
    await api("/api/c/delete-account", {});
    await ACTIONS.signOut();
  },
};

/* ---------------------------------------------------------------- forms: <form data-form="…"> */

const FORMS = {
  async thread({ title, text, category }) {
    if (!title || !text) return;
    const created = await api("/api/c/thread", { categoria: category, titulo: title, texto: text });
    if (created.pendiente) toast(t("in_review.p"));
    location.hash = "#/t/" + created.id;
  },
  async comment({ text }, form) {
    if (!text) return;
    const [page, value] = currentPage();
    const body = { texto: text, [page === "book" ? "md5" : "hilo"]: value };
    if (commentOf(form)) body.padre = commentId(form);
    const created = await api("/api/c/comment", body);
    if (created.pendiente) toast(t("in_review.p"));
    await renderPage();
  },
  async edit({ text }, form) {
    if (!text) return;
    await api("/api/c/edit", { id: commentId(form), texto: text });
    await renderPage();
  },
  async join({ identity }, form) {
    if (!identity) return;
    if (looksLikeToken(identity)) return signIn(identity);
    const button = form.querySelector("button");
    button.textContent = t("checking");
    try {
      await createAccount(identity);
    } finally {
      button.textContent = joinLabel(identity);
    }
  },
};

async function createAccount(nickname) {
  const { reto, dificultad } = await api("/api/c/challenge");
  const nonce = await solveChallenge(reto, dificultad);
  const account = await api("/api/c/join", { apodo: nickname, reto, nonce });
  await changeSession(account.token, true);
}
async function signIn(token) {
  await changeSession(token);
  if (!ME) toast(t("bad_token"));
}

/* ---------------------------------------------------------------- events */

/** Runs one thing at a time per button or form, and shows the error if it fails. */
async function run(element, task) {
  if (element.dataset.busy) return;
  element.dataset.busy = "true";
  try {
    await task();
  } catch (e) {
    toast(e.message);
  } finally {
    delete element.dataset.busy;
  }
}

document.addEventListener("click", (e) => {
  if (e.target.matches("dialog")) return e.target.close(); // the dark area around it
  const button = e.target.closest("[data-action]");
  if (button) run(button, () => ACTIONS[button.dataset.action](button));
});
document.addEventListener("submit", (e) => {
  const form = e.target;
  if (!form.dataset.form) return;
  e.preventDefault();
  const fields = Object.fromEntries([...new FormData(form)].map(([name, value]) => [name, value.trim()]));
  run(form, () => FORMS[form.dataset.form](fields, form));
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) e.target.closest(".editor")?.requestSubmit();
});
document.addEventListener("input", (e) => {
  if (e.target.name === "identity")
    e.target.form.querySelector("button").textContent = joinLabel(e.target.value.trim());
});
document.addEventListener("change", (e) => {
  if (e.target.id !== "show-on-board") return;
  run(e.target, async () => {
    ME = await api("/api/c/settings", { ranking: e.target.checked });
  });
});
window.addEventListener("hashchange", renderPage);

startLanguage(async () => {
  await loadSession();
  await Promise.all([renderAccount(), renderPage()]);
});
