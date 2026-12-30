#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
lastshelf_nucleo.py - The core of The Last Shelf: from the public book torrents, download ONLY what you want.

The Last Shelf is an independent community project. It is not part of Anna's Archive or of any library; it only uses the
metadata and the list of torrents that those libraries published.

lastshelf.py uses it to talk to qBittorrent, to add the plan that the server makes (only the chosen files) and to check
your rules. Only the standard library.
"""
import http.cookiejar
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

# ----------------------------------------------------------------------------- what the server says
# The catalog server is trusted for books, never for paths: these two values end up in the name of a folder or a file.

def torrent_id(btih, magnet=None):
    """The torrent's id in lowercase, or "" if it is not one, or if it is not the one in its magnet."""
    h = btih.lower() if isinstance(btih, str) else ""
    if not re.fullmatch(r"[0-9a-f]{40}", h):
        return ""
    if magnet is not None:
        m = re.search(r"xt=urn:btih:([0-9a-z]+)", magnet.lower()) if isinstance(magnet, str) else None
        if not m or m.group(1) != h:
            return ""
    return h


# what a computer runs when you open it: such a file is kept, as .bin
_RUNS = set("""ade adp apk app appx bash bat cmd com command cpl csh desktop dll dmg elf exe fish gadget hta inf ins ipa isp
jar js jse ksh lnk mht msc msi msix msp mst msu pif pkg pl ps1 psm1 py pyc pyw rb reg scf scr sct sh shb shs sys url vb vbe
vbs vxd workflow ws wsc wsf wsh xll zsh""".split())


def file_ext(ext):
    """The extension to save a book with: letters and numbers only, and never a program's."""
    ext = str(ext or "").strip().lower().lstrip(".")
    return ext if re.fullmatch(r"[a-z0-9]{1,10}", ext) and ext not in _RUNS else "bin"


# ----------------------------------------------------------------------------- text and names

MD5_RE = re.compile(r"(?<![0-9a-f])([0-9a-f]{32})(?![0-9a-f])", re.I)
AACID_RE = re.compile(r"(aacid__[A-Za-z0-9_]+__\d{8}T\d{6}Z__[A-Za-z0-9_]+)")


def key_of(name):
    """The aacid or the md5 that a file has in its name, or None."""
    base = os.path.basename(name)
    m = AACID_RE.search(base)
    if m:
        return m.group(1)
    m = MD5_RE.search(base)
    return m.group(1).lower() if m else None


def norm(s):
    """Lowercase and without accents, to compare text."""
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB", "TB", "PB"):
        if n < 1024 or u == "PB":
            return f"{n:.1f} {u}" if u != "B" else f"{int(n)} B"
        n /= 1024


def utf8_output():
    for f in (sys.stdout, sys.stderr):
        try:
            f.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


# ----------------------------------------------------------------------------- rules
# A book is a list with these columns. Their names, and the ones of the conditions, are the ones in reglas.json.

COLS = ["md5", "tipo", "anio", "idiomas", "extension", "tamano", "titulo", "autor",
        "editorial", "edicion", "isbn13", "colecciones", "torrents", "aacids"]
I = {c: n for n, c in enumerate(COLS)}

TYPE_ALIAS = {
    "no_ficcion": "book_nonfiction", "noficcion": "book_nonfiction", "ficcion": "book_fiction",
    "libro": "book_unknown", "comic": "book_comic", "comics": "book_comic", "manga": "book_comic",
    "revista": "magazine", "revistas": "magazine", "norma": "standards_document",
    "partitura": "musical_score", "articulo": "journal_article", "articulos": "journal_article",
    "audiolibro": "audiobook", "otro": "other",
}


def year_of(s):
    try:
        return int(s[:4]) if s else None
    except ValueError:
        return None


# the columns that each condition looks at
NEEDS = {"tipo": {"tipo"}, "idioma": {"idiomas"}, "formato": {"extension"}, "serie": {"edicion"}, "isbn": {"isbn13"}, "coleccion": {"colecciones"},
         "torrent": {"torrents"}, "texto": {"titulo", "autor", "editorial", "edicion"}, "anio_min": {"anio"}, "anio_max": {"anio"},
         "tamano_min_mb": {"tamano"}, "tamano_max_mb": {"tamano"}, **{k: {k} for k in ("autor", "titulo", "editorial", "md5")}}


class Rule:
    """{condition: value or list of values}. A book matches if it meets all the conditions."""

    def __init__(self, d):
        if not isinstance(d, dict):
            raise ValueError("cada regla debe ser un objeto {condición: valor}")
        self.checks, self.needs = [], []
        as_list = lambda v: v if isinstance(v, list) else [v]
        for k, v in d.items():
            if k.startswith("_") or v in (None, [], ""):
                continue
            if k == "tipo":
                s = {TYPE_ALIAS.get(norm(x), x) for x in as_list(v)}
                self.checks.append(lambda c, s=s: c[I["tipo"]] in s)
            elif k == "idioma":
                s = {norm(x) for x in as_list(v)}
                self.checks.append(lambda c, s=s: any(x in s for x in c[I["idiomas"]].split(",")))
            elif k == "formato":
                s = {norm(x).lstrip(".") for x in as_list(v)}
                self.checks.append(lambda c, s=s: c[I["extension"]] in s)
            elif k in ("autor", "titulo", "editorial", "serie"):
                col = I["edicion" if k == "serie" else k]
                s = [norm(x) for x in as_list(v)]
                self.checks.append(lambda c, s=s, col=col: any(x in norm(c[col]) for x in s))
            elif k == "texto":  # all the words, in any order
                s = [norm(x).split() for x in as_list(v)]
                cols = [I[x] for x in ("titulo", "autor", "editorial", "edicion")]
                self.checks.append(lambda c, s=s, cols=cols: (lambda t: any(all(w in t for w in ws) for ws in s))(
                    norm(" ".join(c[j] for j in cols))))
            elif k == "isbn":
                s = {re.sub(r"[^0-9Xx]", "", x) for x in as_list(v)}
                self.checks.append(lambda c, s=s: any(x in s for x in c[I["isbn13"]].split(",")))
            elif k == "md5":
                s = {x.lower() for x in as_list(v)}
                self.checks.append(lambda c, s=s: c[I["md5"]] in s)
            elif k == "md5_archivo":
                raise ValueError("md5_archivo no se admite aquí; manda la lista en 'md5'")
            elif k == "coleccion":
                s = {norm(x) for x in as_list(v)}
                self.checks.append(lambda c, s=s: any(x in s for x in c[I["colecciones"]].split(",")))
            elif k == "torrent":
                s = [x.lower() for x in as_list(v)]
                self.checks.append(lambda c, s=s: any(x in c[I["torrents"]].lower() for x in s))
            elif k in ("anio_min", "anio_max"):
                limit = int(v)
                op = (lambda a, b: a >= b) if k == "anio_min" else (lambda a, b: a <= b)
                self.checks.append(lambda c, limit=limit, op=op:
                                   (year_of(c[I["anio"]]) is not None) and op(year_of(c[I["anio"]]), limit))
            elif k in ("tamano_min_mb", "tamano_max_mb"):
                limit = float(v) * 1024 * 1024
                op = (lambda a, b: a >= b) if k == "tamano_min_mb" else (lambda a, b: a <= b)
                self.checks.append(lambda c, limit=limit, op=op:
                                   c[I["tamano"]].isdigit() and op(int(c[I["tamano"]]), limit))
            else:
                raise ValueError(f"Condición desconocida en reglas: '{k}'")
            self.needs.append(NEEDS[k])

    def matches(self, c):
        return all(f(c) for f in self.checks)

    def may_match(self, c, known, doubt=True):
        """The same with only some columns known: what cannot be looked at counts as "doubt" says."""
        return all(f(c) if need <= known else doubt for f, need in zip(self.checks, self.needs))


class Rules:
    """{"incluir": [...], "excluir": [...], "siempre": [...]}: include, exclude and always. A book is wanted if it matches
    any rule of "incluir" and none of "excluir", or any of "siempre" whatever the others say. With nothing in "incluir":
    everything, unless there are "siempre" rules (then only those)."""

    def __init__(self, d):
        rules = lambda k: [Rule(r) for r in d.get(k) or [] if r]
        self.include, self.exclude, self.always = rules("incluir"), rules("excluir"), rules("siempre")

    def wants(self, c):
        if any(r.matches(c) for r in self.always):
            return True
        if self.include:
            if not any(r.matches(c) for r in self.include):
                return False
        elif self.always:
            return False
        return not any(r.matches(c) for r in self.exclude)

    def may_ask_for(self, book):
        """Does a rule ask for this book, going by what is known of it ({column: value})? In doubt, yes."""
        known = {k for k in COLS if book.get(k) is not None}
        text = lambda v: ",".join(map(str, v)) if isinstance(v, list) else str(v)
        c = [text(book[k]) if k in known else "" for k in COLS]
        return any(r.may_match(c, known) for r in self.always) or (
            any(r.may_match(c, known) for r in self.include) and not any(r.may_match(c, known, False) for r in self.exclude))


# ----------------------------------------------------------------------------- qBittorrent

_SESSIONS = {}  # (address, user, password) -> the opener with the cookie of the last login


class QBit:
    def __init__(self, url, user, password):
        self.url, key = url.rstrip("/"), (url.rstrip("/"), user, password)
        self.op = _SESSIONS.get(key)
        if self.op:  # we are already in: logging in for every question gets us blocked
            try:
                self.version = self.get("/api/v2/app/version")
                return
            except urllib.error.HTTPError as e:
                _SESSIONS.pop(key, None)
                if e.code not in (401, 403):
                    raise
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        if user:
            # qBittorrent 4 answers "Ok." / "Fails."; qBittorrent 5 answers an empty 204 if you are in
            try:
                r = self.post("/api/v2/auth/login", {"username": user, "password": password}).strip()
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    sys.exit("qBittorrent rechazó el usuario/contraseña (o bloqueó tu IP por muchos intentos).")
                raise
            if r not in ("Ok.", ""):
                sys.exit("qBittorrent rechazó el usuario/contraseña.")
        try:
            self.version = self.get("/api/v2/app/version")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit("qBittorrent pide usuario y contraseña: ponlos en Ajustes, o activa en qBittorrent "
                         "«Omitir autenticación para clientes en localhost».")
            raise
        if user:
            _SESSIONS[key] = self.op

    def req(self, path, data=None):
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        r = urllib.request.Request(self.url + path, data=body, headers={"Referer": self.url})
        with self.op.open(r, timeout=60) as resp:
            return resp.read().decode("utf-8")

    def get(self, path):
        return self.req(path)

    def post(self, path, data):
        return self.req(path, data)

    def info(self, h):
        r = json.loads(self.get(f"/api/v2/torrents/info?hashes={h}"))
        return r[0] if r else None

    def files(self, h):
        try:
            return json.loads(self.get(f"/api/v2/torrents/files?hash={h}"))
        except Exception:
            return []

    def priority(self, h, ids, prio):
        for i in range(0, len(ids), 1000):
            self.post("/api/v2/torrents/filePrio", {"hash": h, "id": "|".join(map(str, ids[i:i + 1000])), "priority": prio})

    def start(self, h):
        for path in ("/api/v2/torrents/resume", "/api/v2/torrents/start"):  # its name in qBittorrent 4 and in 5
            try:
                self.post(path, {"hashes": h})
                return
            except Exception:
                pass

    def stop(self, h):
        for path in ("/api/v2/torrents/pause", "/api/v2/torrents/stop"):  # its name in qBittorrent 4 and in 5
            try:
                self.post(path, {"hashes": h})
                return
            except Exception:
                pass

    def add(self, magnet, folder, category):
        d = {"urls": magnet, "category": category, "stopCondition": "MetadataReceived",
             "paused": "false", "stopped": "false"}
        if folder:
            d["savepath"] = folder
        return self.post("/api/v2/torrents/add", d)


def add_plan(plan, qb, folder=None, category="lastshelf", max_torrents=None, wait=900,
             log=print, stop=None, known=None, unchosen=None, save_unchosen=None):
    """Adds the plan to qBittorrent with only the chosen files marked. Returns (ready, unfinished).
    known: {"hash:index": key} of files that we already renamed (their name no longer has the md5).
    In torrents that qBittorrent already had nothing is unmarked: files are only added."""
    known = known or {}
    # Torrents we added whose files were never chosen (closed, stopped or timed out before that). They still have
    # every file marked, so they must be treated as new: otherwise the whole torrent would be downloaded.
    unchosen = set(unchosen or ())
    save_unchosen = save_unchosen or (lambda s: None)
    ts = [t for t in plan["torrents"] if t.get("btih")]
    if max_torrents:
        ts = ts[:max_torrents]
    v = qb.version.lstrip("v").split(".")
    if int(v[0]) < 4 or (int(v[0]) == 4 and int(v[1]) < 5):
        raise ValueError(f"Hace falta qBittorrent 4.5 o más nuevo (tienes {qb.version}).")
    waiting, had, refused = {}, set(), {}
    for n, t in enumerate(ts, 1):
        h = t["btih"].lower()
        if qb.info(h) is None:
            unchosen.add(h)
            save_unchosen(unchosen)  # before adding it, in case we are closed right after
            qb.add(t["magnet"], folder, category)
        elif h not in unchosen:
            had.add(h)
        waiting[h] = t
        if n % 50 == 0:
            log(f"  añadidos {n:,} de {len(ts):,} torrents...")
    log(f"Esperando la lista de archivos de {len(waiting):,} torrents (puede tardar unos minutos)...")
    limit = time.time() + wait
    ready = 0
    while waiting and not (stop and stop.is_set()):
        if time.time() >= limit:
            # on a network drive qBittorrent can take long to check big torrents: wait while it is at it
            if not any(x["state"].startswith("checking") and x["hash"].lower() in waiting
                       for x in json.loads(qb.get("/api/v2/torrents/info"))):
                break
        for h in list(waiting):
            fs = qb.files(h)
            if not fs:
                continue
            t = waiting[h]
            keys = set(t["claves"])
            ids = [f.get("index", n) for n, f in enumerate(fs)]
            names = set(t.get("nombres") or [])  # for example zlib ids in the old pilimi-zlib torrents

            def is_mine(i, f):
                return (key_of(f["name"]) in keys or known.get(f"{h}:{i}") in keys
                        or os.path.basename(f["name"]) in names)
            yes = [i for i, f in zip(ids, fs) if t.get("contenedor") or is_mine(i, f)]
            chosen = set(yes)
            no = [i for i in ids if i not in chosen]
            try:
                if h not in had:
                    if no:
                        qb.priority(h, no, 0)  # first of all, so that nothing else downloads
                if yes:
                    qb.priority(h, yes, 1)
            except urllib.error.HTTPError as e:
                refused[h] = refused.get(h, 0) + 1
                if refused[h] >= 3:  # without choosing, the whole torrent would be downloaded: better nothing
                    if h not in had:
                        qb.stop(h)
                    del waiting[h]
                    log(f"  ! {t['ruta'].split('/')[-1]}: qBittorrent did not let us choose its files (error {e.code}), "
                        "so it was stopped.")
                continue
            del waiting[h]
            if not yes:
                if h not in had:
                    unchosen.discard(h)
                    save_unchosen(unchosen)
                log(f"  ! {t['ruta'].split('/')[-1]}: el libro no está dentro de este torrent "
                    "(el catálogo de AA se equivoca a veces); no se baja nada de él.")
                continue
            unchosen.discard(h)
            save_unchosen(unchosen)
            qb.start(h)
            ready += 1
            size = sum(f["size"] for i, f in zip(ids, fs) if i in chosen)
            log(f"  ok {t['ruta'].split('/')[-1]}: {len(yes):,} de {len(fs):,} archivos ({human(size)})")
        if waiting:
            time.sleep(3)
    for h in waiting:
        if h in refused and h not in had:
            qb.stop(h)
    log(f"Listos: {ready:,}." + (f" Sin lista de archivos todavía: {len(waiting):,} "
        "(quedan parados; sus libros se eligen solos cuando llegue)." if waiting else ""))
    return ready, len(waiting) + sum(n >= 3 for n in refused.values())
