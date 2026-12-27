// The Last Shelf · community: what each thing looks like · SPDX-License-Identifier: AGPL-3.0-or-later
// Only functions that turn data into HTML. Whatever people write goes through esc().
// The catalog names its fields in Spanish: apodo = nickname, hilo = thread, padre = parent comment, texto = text…

const CATEGORIES = ["general", "help", "requests", "rescue", "translations", "meta"];
const PROBLEMS = ["broken", "wrong_book", "bad_metadata", "duplicate", "bad_quality", "malware"];

/* ---------------------------------------------------------------- small pieces */

const icon = (path, attributes = 'class="icon" aria-hidden="true"') =>
  `<svg ${attributes} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>`;
const ICON_UP = icon("M6 15l6-6 6 6");
const ICON_DOWN = icon("M6 9l6 6 6-6");
const ICON_REPLIES = icon("M4 5h16v11H11l-4 4v-4H4z");
const ICON_SHIELD = icon("M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6zM9 12l2 2 4-4");
const pinIcon = () =>
  icon(
    "M8 3h8l-1.5 7 4 4.5h-13L9.5 10zM12 14.5V21",
    `class="pin" role="img" aria-label="${esc(t("pinned"))}"`,
  );

/** The colour of a person: a hue that only depends on the nickname. */
function hueOf(nickname) {
  let sum = 0;
  for (const letter of String(nickname)) sum = (sum * 31 + letter.codePointAt(0)) % 360;
  return sum;
}
/**
 * The picture of a person: their photo if they have one, over their initial and colour.
 * The catalog sends no photos yet. When it does, `avatar` has to be a path on the catalog itself (/api/…):
 * a picture on someone else's server would tell them who reads each thread.
 */
function avatar(person, size = "") {
  const photo = /^\/api\//.test(person.avatar || "")
    ? `<img src="${esc(API + person.avatar)}" alt="" loading="lazy" onerror="this.remove()">`
    : "";
  const initial = [...String(person.apodo || "?")][0].toUpperCase();
  return `<span class="avatar ${size}" aria-hidden="true" style="--hue:${hueOf(person.apodo)}">${esc(initial)}${photo}</span>`;
}
const nameTag = (nickname) =>
  `<span class="nickname" style="--hue:${hueOf(nickname)}">${esc(nickname)}</span>`;

function roleBadge(role) {
  if (!role || role === "user") return "";
  const label = esc(t(role === "admin" ? "role.admin" : "role.mod"));
  return `<span class="role-badge" tabindex="0" role="img" aria-label="${label}" data-role="${label}">${ICON_SHIELD}</span>`;
}

/** Picture, name and a line below. Everything goes in as HTML except the person. */
const personCard = (person, { detail, badge = "", size = "" }) => `<span class="person-card">
  ${avatar(person, size)}
  <span class="person-text"><span class="person-name">${nameTag(person.apodo)}${badge}</span><small>${detail}</small></span>
</span>`;

const UNITS = [
  ["year", 31536000],
  ["month", 2592000],
  ["day", 86400],
  ["hour", 3600],
  ["minute", 60],
];
function timeAgo(seconds) {
  const elapsed = Date.now() / 1000 - seconds;
  const [unit, length] = UNITS.find(([, s]) => elapsed >= s) || ["minute", 60];
  const relative = new Intl.RelativeTimeFormat(LANG, { numeric: "auto" }).format(
    -Math.max(0, Math.floor(elapsed / length)),
    unit,
  );
  const exact = new Date(seconds * 1000);
  return `<time datetime="${exact.toISOString()}" title="${esc(exact.toLocaleString(LANG))}">${esc(relative)}</time>`;
}

/* ---------------------------------------------------------------- writing */

/** The box to write in. `form` is the name of the function in FORMS (index.js) that sends it. */
function editor({ form, submit, text = "", before = "", tools = "", cancel = false }) {
  return `<form class="editor" data-form="${form}" novalidate>
    ${before}
    <textarea name="text" maxlength="4000" aria-label="${esc(t("write"))}" placeholder="${esc(t("write"))}">${esc(text)}</textarea>
    <div class="editor-bar">
      ${tools}
      ${cancel ? `<button type="button" class="button small" data-action="cancel">${esc(t("cancel"))}</button>` : ""}
      <button class="button small primary">${esc(submit)}</button>
    </div>
  </form>`;
}

const joinPrompt = () =>
  `<p class="sub reply-box">${esc(t("need_nickname"))} <button class="link" data-action="account">${esc(t("enter"))}</button></p>`;

function threadEditor(category) {
  if (!ME) return joinPrompt();
  const allowed = CATEGORIES.filter((c) => c !== "meta" || ME.rol !== "user");
  const options = allowed.map(
    (c) => `<option value="${c}" ${c === category ? "selected" : ""}>${esc(t("cat." + c))}</option>`,
  );
  return editor({
    form: "thread",
    submit: t("post"),
    before: `<input name="title" maxlength="140" aria-label="${esc(t("title"))}" placeholder="${esc(t("title"))}">`,
    tools: `<select name="category" aria-label="${esc(t("categories"))}">${options.join("")}</select>`,
  });
}

/* ---------------------------------------------------------------- list of threads */

function categoriesView(current) {
  const link = (id, href, label) =>
    `<a href="${href}" ${id === current ? 'aria-current="page"' : ""}>${esc(label)}</a>`;
  return link("", "#/", t("everything")) + CATEGORIES.map((c) => link(c, "#/c/" + c, t("cat." + c))).join("");
}

function threadRow(thread, showCategory) {
  const meta = [
    nameTag(thread.apodo),
    showCategory && esc(t("cat." + thread.categoria)),
    timeAgo(thread.ultimo),
    thread.cerrado && esc(t("closed")),
  ];
  return `<div class="thread">
    ${avatar(thread)}
    <div>
      ${thread.fijado ? pinIcon() : ""}<a href="#/t/${Number(thread.id)}">${esc(thread.titulo)}</a>
      <div class="meta">${meta.filter(Boolean).join(" · ")}</div>
    </div>
    <span class="reply-count" title="${num(thread.respuestas)} ${esc(t("replies"))}">${ICON_REPLIES}${num(thread.respuestas)}</span>
  </div>`;
}

function totalsView(totals) {
  const counts = [
    [totals.personas, "people"],
    [totals.total_comentarios, "comments"],
    [totals.total_reportes, "reports"],
    [totals.total_verificados, "verified"],
  ];
  return `<p class="counts">${counts.map(([n, key]) => `${num(n)} ${esc(t(key))}`).join(" · ")}</p>`;
}

function listView(category, threads, totals) {
  const rows = threads.map((thread) => threadRow(thread, !category)).join("");
  return `<h1>${esc(t(category ? "cat." + category : "welcome"))}</h1>
    <p class="sub">${esc(t(category ? "desc." + category : "welcome.p"))}</p>
    ${totals ? totalsView(totals) : ""}
    <details class="new-thread">
      <summary class="button primary">${esc(t("new_thread"))}</summary>
      ${threadEditor(category)}
    </details>
    ${rows || `<p class="empty">${esc(t("no_threads"))}</p>`}`;
}

/* ---------------------------------------------------------------- a thread */

function actionsView(comment, canReply) {
  const vote = (value, label, image) =>
    `<button data-action="vote" data-value="${value}" aria-label="${label}" aria-pressed="${comment.mi_voto === value}">${image}</button>`;
  const button = (action, key) => `<button data-action="${action}">${esc(t(key))}</button>`;
  const own = comment.mio ? button("edit", "edit") + button("remove", "delete") : button("report", "report");
  return `<div class="actions">
    ${vote(1, "+1", ICON_UP)}
    <span class="votes" data-total="${Number(comment.votos)}">${num(comment.votos)}</span>
    ${vote(-1, "−1", ICON_DOWN)}
    ${canReply ? button("reply", "reply") : ""}
    ${ME ? own : ""}
  </div>`;
}

function commentView(comment, { className = "", canReply = false } = {}) {
  return `<article class="comment ${className}" data-id="${Number(comment.id)}">
    ${avatar(comment)}
    <div>
      <div class="byline">
        ${nameTag(comment.apodo)}
        ${roleBadge(comment.rol)}
        ${timeAgo(comment.creado)}
        ${comment.editado ? `<span class="state">${esc(t("edited"))}</span>` : ""}
        ${comment.pendiente ? `<span class="tag warn">${esc(t("in_review"))}</span>` : ""}
      </div>
      <div class="body">${esc(comment.texto)}</div>
      ${actionsView(comment, canReply)}
      <div class="editor-slot"></div>
    </div>
  </article>`;
}

/** Puts each comment under the one it answers. If that one isn't here, the comment goes at the first level. */
function repliesView(comments, canReply) {
  const ids = new Set(comments.map((c) => c.id));
  const byParent = new Map();
  for (const comment of comments) {
    const parent = ids.has(comment.padre) ? comment.padre : null;
    byParent.set(parent, [...(byParent.get(parent) || []), comment]);
  }
  const branch = (parent) =>
    (byParent.get(parent) || [])
      .map((comment) => {
        const answers = branch(comment.id);
        return commentView(comment, { canReply }) + (answers ? `<div class="replies">${answers}</div>` : "");
      })
      .join("");
  return branch(null);
}

function replyBox(submit) {
  return ME ? `<div class="reply-box">${editor({ form: "comment", submit })}</div>` : joinPrompt();
}

function threadView(thread, comments) {
  const [opening, ...replies] = comments;
  const canReply = Boolean(ME) && !thread.cerrado;
  return `<p><a href="#/c/${esc(thread.categoria)}">${esc(t("back"))}</a></p>
    <h1>${esc(thread.titulo)}</h1>
    ${opening ? commentView(opening, { className: "opening-post" }) : ""}
    ${replies.length ? `<h3 class="replies-title">${num(replies.length)} ${esc(t("replies"))}</h3>` : ""}
    ${repliesView(replies, canReply)}
    ${thread.cerrado ? `<p class="sub reply-box">${esc(t("closed"))}</p>` : replyBox(t("reply"))}`;
}

/* ---------------------------------------------------------------- a book, and the notices */

function bookView(md5, book, data) {
  const reported = new Set(data.mis_reportes || []);
  const verified = data.verificados
    ? `<span class="tag good">✔ ${esc(t("verified_by", { n: data.verificados }))}</span>`
    : "";
  const reports = Object.entries(data.reportes || {}).map(
    ([type, n]) =>
      `<span class="tag ${type === "malware" ? "bad" : "warn"}">⚠ ${esc(t("problem." + type))} · ${num(n)}</span>`,
  );
  const problems = PROBLEMS.map((type) => {
    const done = reported.has(type);
    return `<button class="button small" data-action="reportBook" data-type="${type}" ${ME && !done ? "" : "disabled"}>${done ? "✓ " : ""}${esc(t("problem." + type))}</button>`;
  });
  const facts = [book?.autor, book?.extension, book?.idioma].filter(Boolean).map(esc);
  return `<p><a href="#/">${esc(t("back"))}</a></p>
    <div class="book">
      <img src="${API}/api/cover/${md5}" alt="" onerror="this.remove()">
      <div>
        <h1>${esc(book?.titulo || md5)}</h1>
        <p class="sub">${facts.join(" · ")}</p>
        <p class="mono">${md5}</p>
      </div>
    </div>
    <p class="sub">${esc(t("book.p"))}</p>
    <p>${verified}${reports.join("")}</p>
    <p>${esc(t("something_wrong"))}</p>
    <div class="problems">${problems.join("")}</div>
    ${repliesView(data.comentarios_lista, Boolean(ME)) || `<p class="empty">${esc(t("no_comments"))}</p>`}
    ${replyBox(t("post"))}`;
}

function noticeView(notice) {
  const where = notice.hilo
    ? `<a href="#/t/${Number(notice.hilo)}">${esc(notice.titulo)}</a>`
    : `<a href="#/book/${esc(notice.md5)}">${esc(t("notices.on_book"))}</a>`;
  return `<article class="comment">
    ${avatar(notice)}
    <div>
      <div class="byline">${nameTag(notice.apodo)} ${timeAgo(notice.creado)} ${where}</div>
      <div class="body">${esc(notice.texto)}</div>
    </div>
  </article>`;
}
const noticesView = (notices) =>
  `<h1>${esc(t("notices"))}</h1>${notices.map(noticeView).join("") || `<p class="empty">${esc(t("notices.none"))}</p>`}`;

/* ---------------------------------------------------------------- dialogs */

const closeButton = () =>
  `<button type="button" class="close" data-action="close" aria-label="${esc(t("cancel"))}">${CLOSE_ICON}</button>`;

const MAX_NICKNAME = 24;
/** Too long for a nickname counts as a token too: a badly copied one must never become a public nickname. */
const looksLikeToken = (text) => /^tls_/i.test(text) || text.length > MAX_NICKNAME;
const joinLabel = (text) => t(looksLikeToken(text) ? "use_token" : "create_nickname");

const joinView = () => `${closeButton()}
  <h2>${esc(t("join"))}</h2>
  <p>${esc(t("join.p"))}</p>
  <form data-form="join" novalidate>
    <input class="field" name="identity" autofocus autocomplete="off" autocapitalize="none" spellcheck="false" aria-label="${esc(t("nickname_or_token"))}" placeholder="${esc(t("nickname_or_token"))}">
    <div class="dialog-buttons"><button class="button primary">${esc(joinLabel(""))}</button></div>
  </form>`;

const unreadBadge = (unread) => (unread ? `<span class="unread">${num(unread)}</span>` : "");

/** What the account button of the sidebar shows. */
const accountButtonView = (unread) =>
  ME
    ? personCard(ME, { detail: esc(unread ? t("notices.new", { n: unread }) : t("my_account")) })
    : esc(t("enter"));

function accountView(unread, token, showToken) {
  const activity = `${num(ME.comentarios)} ${esc(t("comments"))} · ${num(ME.reportes)} ${esc(t("reports"))}`;
  return `${closeButton()}
  <h2 class="account-title" tabindex="-1" autofocus>${personCard(ME, { detail: activity, badge: roleBadge(ME.rol), size: "large" })}</h2>
  <div class="account-rows">
    <a href="#/notices" data-action="close">${esc(t("notices"))} ${unreadBadge(unread)}</a>
    <label>${esc(t("show_on_board"))} <input type="checkbox" class="switch" id="show-on-board" ${ME.ranking ? "checked" : ""}></label>
    <details ${showToken ? "open" : ""}>
      <summary>${esc(t("show_token"))}</summary>
      <p>${esc(t("your_token"))}</p>
      <div class="mono token">${esc(token)}</div>
      <div class="dialog-buttons"><button class="button small" data-action="copyToken">${esc(t("copy"))}</button></div>
    </details>
  </div>
  <div class="dialog-buttons account-exit">
    <button class="link danger" data-action="deleteAccount">${esc(t("delete_account"))}</button>
    <button class="button small" data-action="signOut">${esc(t("sign_out"))}</button>
  </div>`;
}

const questionView = ({ title, submit, withText, danger }) => `<form method="dialog">
  <h3>${esc(title)}</h3>
  ${withText ? `<textarea class="field" maxlength="500" aria-label="${esc(title)}"></textarea>` : ""}
  <div class="dialog-buttons">
    <button type="button" class="button small" data-action="close">${esc(t("cancel"))}</button>
    <button class="button small ${danger ? "danger" : "primary"}" value="yes">${esc(submit)}</button>
  </div>
</form>`;
