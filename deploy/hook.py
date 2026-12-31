#!/usr/bin/env python3
"""The Last Shelf request hook — a tiny token-protected HTTP endpoint so other tools
(Readarr/Sonarr/Radarr webhooks, Overseerr/Jellyseerr, a curl, a custom script) can ask
The Last Shelf to fetch a book. It extracts a title/author or md5 from the request and runs
`lastshelf get ...` in the background (returns immediately; the download happens async).

Runs on the HOST (it shells out to the `lastshelf` wrapper, which `docker exec`s into the
VPN-isolated container). Configure via /opt/lastshelf/hook.env; run via systemd.

Endpoints:
  GET  /health                 -> 200 {"ok":true}            (no auth)
  POST /get  (or GET /get)     -> 202 {"ok":true,"action":"get","args":[...]}   (auth required)

Auth (any one): header  X-Api-Key: <token>  |  Authorization: Bearer <token>
                query    ?token=<token>  or  ?apikey=<token>

Request body/params understood (first match wins):
  - md5=<32 hex>                         -> get that exact copy
  - query=<text>  (or q=)                -> auto-pick + get
  - title=<text> [&author=<text>]        -> get "title author"
  - *arr webhook JSON (book/books/remoteBook/+author, or movie/series title)
  - Overseerr/Jellyseerr JSON (subject)
  - format / fmt = epub|pdf|azw3|mobi|fb2 -> passed as --<fmt>
A Test/ping event (eventType=Test, notification_type=TEST_NOTIFICATION) returns 200, no action.
"""
import os, sys, json, hmac, re, subprocess, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = os.environ.get("HOOK_TOKEN", "")
BIND = os.environ.get("HOOK_BIND", "0.0.0.0")
PORT = int(os.environ.get("HOOK_PORT", "8766"))
LASTSHELF_BIN = os.environ.get("LASTSHELF_BIN", "/usr/local/bin/lastshelf")
LOG = os.environ.get("HOOK_GET_LOG", "/opt/lastshelf/hook-get.log")
_HEX32 = re.compile(r"^[0-9a-f]{32}$", re.I)
_FMTS = ("epub", "pdf", "azw3", "mobi", "fb2", "cbz")


def _clean(s):
    if not isinstance(s, (str, int, float)) or isinstance(s, bool):
        return ""                                  # ignore dicts/lists/None (e.g. a nested author object)
    s = str(s).strip()
    s = re.sub(r"\s*\(\d{4}\)\s*$", "", s)        # drop a trailing "(2021)" year, Overseerr-style
    return s


def _extract(payload, qs):
    """Return (args_list_for_get, note) or (None, reason). payload: dict; qs: dict of str->str."""
    get = lambda k: payload.get(k) if isinstance(payload, dict) else None
    # test/ping events: acknowledge, do nothing
    ev = str(get("eventType") or get("notification_type") or qs.get("eventType") or "").lower()
    if ev in ("test", "test_notification"):
        return None, "test"

    fmt = (get("format") or get("fmt") or qs.get("fmt") or qs.get("format") or "").lower()
    fmt_args = [f"--{fmt}"] if fmt in _FMTS else []

    # 1) explicit md5
    md5 = _clean(get("md5") or qs.get("md5"))
    if _HEX32.match(md5):
        return ["get", md5.lower()], f"md5 {md5.lower()}"

    # 2) explicit free-text query
    q = _clean(get("query") or get("q") or qs.get("query") or qs.get("q"))
    if q:
        return ["get", q, *fmt_args], f"query {q!r}"

    # 3) explicit title (+author)
    title = _clean(get("title") or qs.get("title"))
    author = _clean(get("author") or qs.get("author"))

    # 4) *arr webhook shapes
    if not title and isinstance(payload, dict):
        book = get("book") or get("remoteBook") or {}
        books = get("books") or []
        if not book and isinstance(books, list) and books:
            book = books[0]
        if isinstance(book, dict):
            title = title or _clean(book.get("title"))
            a = book.get("author") or {}
            author = author or _clean((a.get("authorName") if isinstance(a, dict) else a) or book.get("authorName"))
        au = get("author") or {}
        if isinstance(au, dict):
            author = author or _clean(au.get("authorName") or au.get("name"))
        for k in ("movie", "series", "album", "artist"):      # generic title carriers
            v = get(k)
            if isinstance(v, dict) and not title:
                title = _clean(v.get("title") or v.get("name"))

    # 5) Overseerr/Jellyseerr subject
    if not title and isinstance(payload, dict):
        title = _clean(get("subject"))

    if title:
        q = (title + " " + author).strip() if author else title
        return ["get", q, *fmt_args], f"title {q!r}"
    return None, "no md5/query/title in request"


class Handler(BaseHTTPRequestHandler):
    server_version = "LastShelfHook/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("hook: " + (fmt % args) + "\n")

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authed(self, qs):
        if not TOKEN:
            return False
        supplied = ""
        h = self.headers.get("X-Api-Key") or ""
        a = self.headers.get("Authorization") or ""
        if a.lower().startswith("bearer "):
            supplied = a[7:].strip()
        supplied = supplied or h or qs.get("token", "") or qs.get("apikey", "")
        return bool(supplied) and hmac.compare_digest(supplied, TOKEN)

    def _handle(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}

        if path == "/health":
            return self._send(200, {"ok": True, "service": "lastshelf-hook"})
        if path not in ("/get", "/"):
            return self._send(404, {"ok": False, "error": "not found"})
        if not self._authed(qs):
            return self._send(401, {"ok": False, "error": "unauthorized"})

        payload = {}
        n = int(self.headers.get("Content-Length") or 0)
        if n > 0:
            raw = self.rfile.read(min(n, 1 << 20))
            ctype = (self.headers.get("Content-Type") or "").lower()
            try:
                if "application/json" in ctype or raw[:1] in (b"{", b"["):
                    payload = json.loads(raw.decode("utf-8", "replace"))
                else:
                    payload = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("utf-8", "replace")).items()}
            except ValueError:
                payload = {}
        if not isinstance(payload, dict):
            payload = {}

        args, note = _extract(payload, qs)
        if args is None and note == "test":
            self.log_message("test event acknowledged")
            return self._send(200, {"ok": True, "test": True})
        if args is None:
            return self._send(400, {"ok": False, "error": note})

        # fire-and-forget: get blocks while planning, so run it detached
        try:
            with open(LOG, "a") as logf:
                logf.write(f"\n=== {note} ===\n")
                subprocess.Popen([LASTSHELF_BIN, *args], stdout=logf, stderr=logf, start_new_session=True)
        except OSError as e:
            return self._send(500, {"ok": False, "error": f"could not start lastshelf: {e}"})
        self.log_message("triggered: lastshelf %s", " ".join(args))
        return self._send(202, {"ok": True, "action": "get", "args": args, "matched": note})

    do_GET = _handle
    do_POST = _handle


def main():
    if not TOKEN:
        sys.exit("HOOK_TOKEN is required (set it in /opt/lastshelf/hook.env).")
    srv = ThreadingHTTPServer((BIND, PORT), Handler)
    sys.stderr.write(f"lastshelf-hook listening on {BIND}:{PORT}\n")
    srv.serve_forever()


if __name__ == "__main__":
    main()
