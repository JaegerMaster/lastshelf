#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
lastshelf.py - The program that each person runs. It opens its page in the browser.

  python lastshelf.py            (opens http://127.0.0.1:8765)

- It searches and shows books on the catalog server (it does not download the index).
- It keeps your lists ("want" / "don't want") and rules in the data/ folder.
- It makes the plan on the server and hands it to its own engine or to YOUR qBittorrent, which download only the chosen
  files and then keep sharing them (seeding).
"""
import argparse
import contextlib
import errno
import html
import http.client
import csv
import gzip
import io
import itertools
import json
import ssl
import socket
import os
import re
import shutil
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lastshelf_library as library  # noqa: E402
import lastshelf_nucleo as core  # noqa: E402
from lastshelf_plans import Plans, Stopped, says_something  # noqa: E402
import lastshelf_reader as reader  # noqa: E402

# LastShelf.exe (see windows/): your data goes next to the exe. RUNTIME says which Python and libraries it carries;
# it is None when the app runs from source, or in the .exe of 1.4.5 and older.
RUNTIME = getattr(sys, "lastshelf_runtime", None)
HOME = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else HERE
DATA = os.environ.get("LASTSHELF_DATA") or os.environ.get("LASTSHELF_DATOS") or os.path.join(HOME, "data")
_OLD_DATA = os.path.join(HOME, "mis_datos")  # versions up to 1.1: it is renamed to data/ by itself
# Optional login (required if it is open to other computers). Set it with --user/--password or with the variables
# LASTSHELF_USER / LASTSHELF_PASSWORD.
ACCESS = {"usuario": os.environ.get("LASTSHELF_USER") or os.environ.get("LASTSHELF_USUARIO", ""),
          "clave": os.environ.get("LASTSHELF_PASSWORD") or os.environ.get("LASTSHELF_CLAVE", "")}
DEFAULTS = {
    "servidor": "https://catalog.thelastshelf.org",
    # what downloads and shares: "auto", "engine" (our own, with nothing to install) or "qbittorrent"
    "metodo_descarga": "auto",
    "qbit_url": "http://localhost:8080", "qbit_usuario": "", "qbit_clave": "",
    "carpeta": "", "categoria": "lastshelf", "nombres_legibles": True,
    # books inside .tar/.zip packages: download only their pieces with our own engine (libtorrent)
    "piezas": True, "puerto_piezas": 6891, "extras": True, "carpeta_piezas": "",
    "servidor_clave": "",  # if the catalog server has a key
    # every 30 minutes it sends the catalog only 3 anonymous numbers (books, bytes and torrents you share) and the
    # version, with a random id of this installation: no IP is kept, no names of books. false = do not send.
    "estadisticas_anonimas": False,  # off until you turn them on
    # with them, also the torrents of the library that you shared by yourself in qBittorrent: only if you say so. The page
    # asks once.
    "stats_outside": False, "stats_outside_asked": False,
    # on the map of torrents of the website: show your nickname next to the pieces you keep (if not, "anonymous")
    "apodo_en_mapa": False,
    # ask our own site, at most every 12 hours, whether there is a newer version. It sends nothing about you.
    "check_updates": True,
    # share the books in the folders you added, from where they are. Off until you turn it on in My books.
    "share_mine": False, "share_mine_folder": "",
    # calibre can empty a folder into its library: a copy of each book you chose is left in this one. "" = no copies
    "calibre_folder": "",
    # GB you lend with "Donate space": the last time is remembered. 0 = you never chose it
    "donar_gb": 0,
    # what you do not want when you lend space: "comics", "magazines", "papers"
    "donate_skip": [],
}
DONATE_KINDS = ("comics", "magazines", "papers")
VERSION = "1.5.1"
DONATED = "-donated"  # suffix of the qBittorrent category for what you lend


# On disk everything is in English (names of files and keys); inside, the code uses the names it always had.
FILES = {"listas.json": "lists.json", "reglas.json": "rules.json", "fichas.json": "catalog_cache.json",
            "nombres.json": "readable_names.json", "carpetas.json": "folders.json", "comunidad.json": "community.json",
            "instalacion.json": "install.json", "verificados_enviados.json": "verified_sent.json",
            "portadas_enviadas.json": "covers_sent.json", "donaciones_pendientes.json": "donation_pending.json",
            "bloques_donados.json": "donated_blocks.json",
            "inventario.csv": "inventory.csv", "piezas": "pieces", "portadas": "covers"}
KEYS = {
    "config.json": {"metodo_descarga": "download_method", "servidor": "server", "servidor_clave": "server_key", "qbit_usuario": "qbit_user", "qbit_clave": "qbit_password",
                    "carpeta": "folder", "categoria": "category", "nombres_legibles": "readable_names", "piezas": "pieces",
                    "puerto_piezas": "pieces_port", "carpeta_piezas": "pieces_folder", "estadisticas_anonimas": "share_stats", "apodo_en_mapa": "nickname_on_map",
                    "donar_gb": "donate_gb"},
    "listas.json": {"quiero": "want", "no_quiero": "dont_want"},
    "reglas.json": {"incluir": "include", "excluir": "exclude", "siempre": "always"},
}


def data_path(n):
    return os.path.join(DATA, FILES.get(n, n))


def migrate_data():
    """From 1.1 to 1.2: mis_datos/ -> data/ and files with names in English. It only renames (does not copy)."""
    if not os.environ.get("LASTSHELF_DATA") and not os.environ.get("LASTSHELF_DATOS") \
            and os.path.isdir(_OLD_DATA) and not os.path.exists(DATA):
        os.rename(_OLD_DATA, DATA)
    if os.path.isdir(DATA):
        for old, new in FILES.items():
            a, b = os.path.join(DATA, old), os.path.join(DATA, new)
            if os.path.exists(a) and not os.path.exists(b):
                os.rename(a, b)


# What you decided and nobody can give back: the version before is kept next to each one (.bak), and one that is
# damaged is put aside (.bad) instead of being written over.
PRECIOUS = {"listas.json": dict, "reglas.json": dict, "carpetas.json": list, "config.json": dict, "comunidad.json": dict}
_WRITING = threading.RLock()  # two tasks can save the same file at once, and they share its temporary name


def _load(path, kind=None):
    """The JSON of a file. FileNotFoundError if there is none, ValueError if it is damaged or it is not a "kind"."""
    for attempt in range(20):
        try:
            with open(path, encoding="utf-8") as fh:
                obj = json.load(fh)
            break
        except PermissionError:  # Windows, while another program looks at it
            if not kind or attempt == 19:
                raise
            time.sleep(0.05)
    if kind and not isinstance(obj, kind):
        raise ValueError("not what this file has to have")
    return obj


def _repair(n, default):
    """A precious file cannot be read: it is put aside, and the copy of the version before takes its place."""
    path = data_path(n)
    with _WRITING:
        try:
            return _load(path, PRECIOUS[n])  # another request has just repaired it
        except FileNotFoundError:
            return default
        except ValueError:
            pass
        try:
            back = _load(path + ".bak", PRECIOUS[n])
        except (OSError, ValueError):
            back = None
        kept = f"{os.path.basename(path)}.bad-{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 10 ** 6}"
        os.replace(path, os.path.join(DATA, kept))
        if back is not None:
            shutil.copyfile(path + ".bak", path)
        save_json("damaged.json", damaged_files() + [
            {"file": os.path.basename(path).split(".")[0], "kept": kept, "recovered": back is not None}])
        return default if back is None else back


def damaged_files(look=False):
    """The damaged files that the page has to tell you about. look=True: first reads all of them, not only the ones that
    something has needed so far."""
    for n in PRECIOUS if look else ():
        with contextlib.suppress(Exception):
            read_json(n, None)
    try:
        return _load(data_path("damaged.json"), list)  # with "list" it insists if another program has it open
    except (OSError, ValueError):
        return []


def _keep_before(path, kind):
    """The version that is about to be replaced becomes the .bak, only if it is whole."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        if raw.strip()[:1] + raw.strip()[-1:] == (b"[]" if kind is list else b"{}"):
            with open(path + ".bak.tmp", "wb") as fh:
                fh.write(raw)
            os.replace(path + ".bak.tmp", path + ".bak")
    except OSError:
        pass  # a copy that cannot be made does not stop you from saving


def read_json(n, default):
    kind = PRECIOUS.get(n)
    try:
        obj = _load(data_path(n), kind)
    except FileNotFoundError:
        return default
    except OSError:
        if kind and n != "config.json":  # taking it as empty would write over it at the next change
            raise RuntimeError(f"No puedo leer {data_path(n)}")
        return default
    except ValueError:
        if not kind:
            return default
        obj = _repair(n, default)
    if n in KEYS and isinstance(obj, dict):
        inv = {v: k for k, v in KEYS[n].items()}
        obj = {inv.get(k, k): v for k, v in obj.items()}
    return obj


def json_steps(obj, step=1000):
    """JSON in pieces: a single json.dumps of a big list stops every other request until it ends. A piece never has more
    than "step" entries of a list or a dictionary."""
    if isinstance(obj, dict) and any(isinstance(v, (dict, list)) for v in obj.values()) or \
            isinstance(obj, (dict, list)) and len(obj) > step:
        pairs = isinstance(obj, dict)
        yield "{" if pairs else "["
        first, small = True, []

        def flush():
            return ("" if first else ", ") + json.dumps(dict(small) if pairs else small, ensure_ascii=False)[1:-1]
        for x in list(obj.items()) if pairs else obj:
            v = x[1] if pairs else x
            if isinstance(v, (dict, list)) and len(v) > step:
                if small:
                    yield flush()
                    first, small = False, []
                yield ("" if first else ", ") + (json.dumps(str(x[0])) + ": " if pairs else "")
                yield from json_steps(v, step)
                first = False
                continue
            small.append(x)
            if len(small) >= step:
                yield flush()
                first, small = False, []
        if small:
            yield flush()
        yield "}" if pairs else "]"
    else:
        yield json.dumps(obj, ensure_ascii=False)


def save_json(n, obj, small=False):
    """small=True for what only the app reads and can be big: without spaces and in steps."""
    os.makedirs(DATA, exist_ok=True)
    if n in KEYS and isinstance(obj, dict):
        obj = {KEYS[n].get(k, k): v for k, v in obj.items()}
    tmp = data_path(n) + ".tmp"
    with _WRITING:
        with open(tmp, "w", encoding="utf-8") as fh:
            if small:
                for piece in json_steps(obj):
                    fh.write(piece)
            else:
                json.dump(obj, fh, ensure_ascii=False, indent=1)
            if n in PRECIOUS:  # on the disk before it takes the place of the good one
                fh.flush()
                os.fsync(fh.fileno())
        if n in PRECIOUS:
            _keep_before(data_path(n), PRECIOUS[n])
        os.replace(tmp, data_path(n))


def change_json(n, default, change):
    """Reads a file, changes it and saves it in one go: what another request saves meanwhile is not undone. "change" gets
    what there is and returns what has to be; anything slow (a question to qBittorrent, a disk) goes before."""
    with _WRITING:
        obj = change(read_json(n, default))
        save_json(n, obj)
        return obj


def set_config(**keys):
    return change_json("config.json", {}, lambda c: dict(c, **keys))


def add_folder(folder):
    """One more of «your folders», if it was not there."""
    folder = os.path.normpath(folder)
    return change_json("carpetas.json", [], lambda cs: cs if folder in [os.path.normpath(x) for x in cs] else cs + [folder])


# In Docker/servers the settings can come from environment variables (LASTSHELF_SERVER, QBIT_URL, ...).
# (the names in Spanish still work, for compatibility)
ENVIRONMENT = {"metodo_descarga": ("LASTSHELF_DOWNLOAD_METHOD",), "servidor": ("LASTSHELF_SERVER", "LASTSHELF_SERVIDOR"), "servidor_clave": ("LASTSHELF_SERVER_KEY", "LASTSHELF_SERVIDOR_CLAVE"),
           "qbit_url": ("QBIT_URL",), "qbit_usuario": ("QBIT_USER", "QBIT_USUARIO"), "qbit_clave": ("QBIT_PASSWORD", "QBIT_CLAVE"),
           "carpeta": ("LASTSHELF_FOLDER", "LASTSHELF_CARPETA"), "carpeta_piezas": ("LASTSHELF_PIECES_FOLDER", "LASTSHELF_CARPETA_PIEZAS"),
           "puerto_piezas": ("LASTSHELF_PIECES_PORT", "LASTSHELF_PUERTO_PIEZAS"), "donar_gb": ("LASTSHELF_DONATE_GB",)}


def config():
    c = dict(DEFAULTS)
    for k, vs in ENVIRONMENT.items():
        for v in vs:
            if os.environ.get(v):
                c[k] = os.environ[v]
                break
    c.update(read_json("config.json", {}))
    if not str(c.get("servidor") or "").strip():  # left blank in Settings: use our own catalog
        c["servidor"] = DEFAULTS["servidor"]
    try:  # from an environment variable it comes as text
        c["donar_gb"] = donate_gb(c.get("donar_gb"))
    except ValueError:
        c["donar_gb"] = 0
    c["donate_skip"] = donate_skip(c.get("donate_skip"))
    return c


def donate_skip(v):
    """The kinds left out when lending space, without anything else that a file or a request may bring."""
    return [k for k in DONATE_KINDS if isinstance(v, list) and k in v]


def donate_gb(v):
    """The GB to donate as a number (an integer if it has no decimals). Fails if it is not a number >= 0."""
    if v is None or v == "":
        return 0
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise ValueError("donate_gb: un número de GB")
    try:
        g = float(v)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("donate_gb: un número de GB") from None
    if not 0 <= g < float("inf"):
        raise ValueError("donate_gb: un número de GB")
    return int(g) if g.is_integer() else g


ROUTES = [
    ("/api/c/delete-account", "/api/c/borrar_cuenta"),
    ("/api/community/leave", "/api/comunidad/salir"),
    ("/api/community/token", "/api/comunidad/token"),
    ("/api/community/join", "/api/comunidad/registro"),
    ("/api/pieces/remove", "/api/piezas/quitar"),
    ("/api/community/me", "/api/comunidad/yo"),
    ("/api/qbit/status", "/api/qbit/estado"),
    ("/api/c/challenge", "/api/c/reto"),
    ("/api/c/summaries", "/api/c/resumenes"),
    ("/api/c/guardians", "/api/c/guardianes"),
    ("/api/file-cover", "/api/tapa_local"),
    ("/api/c/settings", "/api/c/ajustes"),
    ("/api/c/moderate", "/api/c/moderar"),
    ("/api/inventory", "/api/inventario"),
    ("/api/method", "/api/metodo"),
    ("/api/qbit/test", "/api/qbit/probar"),
    ("/api/task/stop", "/api/tarea/parar"),
    ("/api/seed", "/api/sembrar"),
    ("/api/qbit/remove", "/api/qbit/quitar"),
    ("/api/c/comment", "/api/c/comentar"),
    ("/api/c/threads", "/api/c/hilos"),
    ("/api/c/notices", "/api/c/avisos"),
    ("/api/download", "/api/descargar"),
    ("/api/transfer", "/api/transferencia"),
    ("/api/my-cover", "/api/tapa_md5"),
    ("/api/my-pieces", "/api/mis_piezas"),
    ("/api/c/delete", "/api/c/borrar"),
    ("/api/c/thread", "/api/c/hilo"),
    ("/api/c/report", "/api/c/reportar"),
    ("/api/c/verify", "/api/c/verificar"),
    ("/api/c/recent", "/api/c/recientes"),
    ("/api/folders", "/api/carpetas"),
    ("/api/library", "/api/mis_libros"),
    ("/api/search", "/api/buscar"),
    ("/api/donate", "/api/donar"),
    ("/api/reader", "/api/lector"),
    ("/api/pieces", "/api/piezas"),
    ("/api/rename", "/api/renombrar"),
    ("/api/c/join", "/api/c/registro"),
    ("/api/c/edit", "/api/c/editar"),
    ("/api/c/vote", "/api/c/votar"),
    ("/api/c/flag", "/api/c/marcar"),
    ("/api/c/book", "/api/c/libro"),
    ("/api/adopt", "/api/adoptar"),
    ("/api/lists", "/api/listas"),
    ("/api/cover", "/api/portada_md5"),
    ("/api/rules", "/api/reglas"),
    ("/api/open", "/api/abrir"),
    ("/api/book", "/api/libro"),
    ("/api/task", "/api/tarea"),
    ("/api/c/me", "/api/c/yo"),
    ("/file", "/archivo"),
    ("/read", "/libro"),
]

def inner_route(p):
    """The public routes are short and in English; inside they are still called as always (and the old ones still work,
    for the programs that have not been updated yet)."""
    route, sep, rest = p.partition("?")
    for en, es in ROUTES:
        if route == en or route.startswith(en + "/"):
            return es + route[len(en):] + sep + rest
    return p


# ----------------------------------------------------------------------------- servidor remoto

def _tls_context():
    """HTTPS that works on every Windows. Python only trusts the roots Windows already has, and Windows
    downloads many of them only when a browser first needs one: on a PC that never met ISRG Root X2 (the
    root of our certificate) Python said "the secure connection failed" while the browser opened the site.
    So we trust both: the Windows store (it also has the roots of antivirus that inspect HTTPS) and the
    certifi list bundled with the app. The Python of python.org on macOS has no roots at all: there we also
    read the file that comes with the system."""
    ctx = ssl.create_default_context()
    if sys.platform == "darwin":
        with contextlib.suppress(OSError):  # ssl.SSLError is an OSError too
            ctx.load_verify_locations("/etc/ssl/cert.pem")
    with contextlib.suppress(Exception):
        import certifi
        ctx.load_verify_locations(certifi.where())
    return ctx


_CONNECT_WAIT = 4  # seconds for each address of a site before trying the next one
_FAMILY = {"works": None}  # IPv4 or IPv6, the one that answered last


def _connect(address, timeout=None, source_address=None):
    """Opens a connection without getting stuck. A site has several addresses, usually IPv6 first, and Python waits the
    whole timeout on each one: where IPv6 is broken, every request lost minutes. Browsers and curl move on by
    themselves. Here each address gets a few seconds, and the kind that worked goes first the next time."""
    if not isinstance(timeout, (int, float)):
        timeout = socket.getdefaulttimeout()
    found = socket.getaddrinfo(*address, 0, socket.SOCK_STREAM)
    found.sort(key=lambda a: a[0] != _FAMILY["works"])  # keeps the order of the system inside each kind
    waits = [_CONNECT_WAIT, timeout] if timeout is None or timeout > _CONNECT_WAIT else [timeout]
    last, slow = OSError("no address"), False
    for wait in waits:  # a slow line gets a second round with all the time
        for family, kind, protocol, _, where in found:
            sock = None
            try:
                sock = socket.socket(family, kind, protocol)
                sock.settimeout(wait)
                if source_address:
                    sock.bind(source_address)
                sock.connect(where)
                sock.settimeout(timeout)
                _FAMILY["works"] = family
                return sock
            except OSError as e:
                last, slow = e, slow or isinstance(e, socket.timeout)
                if sock is not None:
                    sock.close()
        if not slow:
            break
    raise last


class _Connection(http.client.HTTPSConnection):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._create_connection = _connect


class _Https(urllib.request.HTTPSHandler):
    def __init__(self):
        self.tls = _tls_context()
        super().__init__(context=self.tls)

    def https_open(self, req):
        return self.do_open(_Connection, req, context=self.tls)


urllib.request.install_opener(urllib.request.build_opener(_Https()))


_GOOD = {"url": None}  # the last server that answered


def _network_reason(e):
    """The reason of a network failure in fixed words (Windows gives them in the language of the system)."""
    r = getattr(e, "reason", e)
    n = getattr(r, "winerror", None) or getattr(r, "errno", None)
    if isinstance(r, socket.timeout) or isinstance(e, socket.timeout) or n in (10060, 110):
        return "no respondió a tiempo"
    if isinstance(r, socket.gaierror):
        return "no existe esa dirección"
    if n in (10054, 104):
        return "se cortó la conexión"
    if n in (10061, 111):
        return "nadie escucha en esa dirección"
    if isinstance(r, ssl.SSLError):
        return "falló la conexión segura (https)"
    return str(r)


class NoAnswer(RuntimeError):
    """The catalog did not answer: asking again later can work."""


def ask_server(route, body=None, timeout=120, headers=None, as_bytes=False):
    """Asks the catalog server. Settings can have several (separated by spaces): if one does not answer, the next one
    is tried."""
    urls = [u.rstrip("/") for u in config()["servidor"].split() if u.strip()]
    if _GOOD["url"] in urls:
        urls.remove(_GOOD["url"]); urls.insert(0, _GOOD["url"])
    data = None
    head = {"Accept-Encoding": "gzip", "User-Agent": "LastShelf/" + VERSION}
    if config().get("servidor_clave"):
        head["Authorization"] = "Bearer " + config()["servidor_clave"]
    head.update(headers or {})
    if body is not None:
        data = gzip.compress(json.dumps(body).encode("utf-8"))
        head.update({"Content-Type": "application/json", "Content-Encoding": "gzip"})
    last = "sin servidor configurado"
    for base in urls:
        req = urllib.request.Request(base + route, data=data, headers=head)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                _GOOD["url"] = base
                return raw if as_bytes else json.loads(raw)
        except urllib.error.HTTPError as e:
            if e.code in (502, 503, 504, 530):  # down, or behind a tunnel that is off: try another one
                last = f"{base} respondió {e.code}"
                continue
            try:
                msg = json.loads(e.read()).get("error")
            except Exception:  # noqa: BLE001
                msg = str(e)
            raise RuntimeError(f"servidor: {msg}")
        except (urllib.error.URLError, OSError) as e:
            last = f"no puedo conectar con {base} ({_network_reason(e)})"
    raise NoAnswer(last)


# ----------------------------------------------------------------------------- comunidad
# The community token (your nickname) lives only in this file on your computer: never in the browser.

def _community_token():
    return (read_json("comunidad.json", {}) or {}).get("token") or ""


def community(route, body=None):
    t = _community_token()
    return ask_server(route, body, timeout=30, headers={"X-Community-Token": t} if t else None)


def community_join(nickname):
    import hashlib
    r = ask_server("/api/c/challenge", timeout=30)
    challenge, bits, n = r["reto"], int(r["dificultad"]), 0
    while int.from_bytes(hashlib.sha256(f"{challenge}:{n}".encode()).digest()[:4], "big") >> (32 - bits):
        n += 1
    me = ask_server("/api/c/join", {"apodo": nickname, "reto": challenge, "nonce": n}, timeout=30)
    save_json("comunidad.json", {"token": me["token"]})
    return community("/api/c/me")


def community_use_token(token):
    token = (token or "").strip()
    if not token.startswith("tls_"):
        raise ValueError("that is not a community token")
    me = ask_server("/api/c/me", timeout=30, headers={"X-Community-Token": token})
    save_json("comunidad.json", {"token": token})
    return me


# ----------------------------------------------------------------------------- background tasks

class Task:
    def __init__(self):
        self.name, self.log, self.active, self.end, self.data = "", [], False, None, None
        self.stop = threading.Event()

    def start(self, name, fn):
        if self.active:
            raise RuntimeError(f"ya hay una tarea en marcha: {self.name}")
        self.name, self.log, self.active, self.end, self.data = name, [], True, None, None
        self.stop.clear()

        def work():
            try:
                fn(self)
                self.end = "ok"
            except Stopped:
                self.end = "ok"
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                self.write(f"ERROR: {e}")
                self.end = "error"
            self.active = False
        threading.Thread(target=work, daemon=True).start()

    def write(self, txt):
        for line in str(txt).splitlines() or [""]:
            self.log.append(line)
        del self.log[:-500]

    def state(self):
        return {"nombre": self.name, "activa": self.active, "fin": self.end, "log": self.log[-200:], "datos": self.data}


TASK = Task()


def qbit():
    c = config()
    try:
        return core.QBit(c["qbit_url"], c["qbit_usuario"], c["qbit_clave"])
    except urllib.error.HTTPError as e:
        if e.code == 403:
            raise RuntimeError("qBittorrent rechazó el acceso: revisa usuario y contraseña en Ajustes.")
        raise RuntimeError(f"qBittorrent respondió con error {e.code}.")
    except (urllib.error.URLError, OSError):
        raise RuntimeError(f"No encuentro qBittorrent en {c['qbit_url']}. ¿Está abierto y con la interfaz web "
                           "activada (Herramientas → Opciones → Interfaz web)?")
    except SystemExit as e:
        raise RuntimeError(str(e))


# ----------------------------------------------------------------------------- what downloads

METHODS = ("auto", "engine", "qbittorrent")
_QBIT_UP = {"t": 0, "ok": None, "version": "", "error": "", "lock": threading.Lock()}


def qbit_up(fresh=False):
    """Does qBittorrent answer with the data in Settings? It is remembered for a minute: asking a port where there is
    nobody takes seconds."""
    with _QBIT_UP["lock"]:
        if _QBIT_UP["ok"] is None or time.time() - _QBIT_UP["t"] > (3 if fresh else 60):
            try:
                _QBIT_UP.update(ok=True, version=qbit().version, error="")
            except Exception as e:  # noqa: BLE001
                _QBIT_UP.update(ok=False, version="", error=str(e))
            _QBIT_UP["t"] = time.time()
        return _QBIT_UP["ok"]


def _qbit_up_soon(wait=1.5):
    """Asks it behind the scenes and only waits a moment: the page has to know at once what downloads now, and a
    qBittorrent on another computer that is off takes many seconds to fail."""
    thread = threading.Thread(target=qbit_up, daemon=True)
    thread.start()
    thread.join(wait)


_QBIT_STATUS = {"data": None, "t": 0, "round": 0, "thread": None, "lock": threading.Lock()}


def _read_qbit_status(round_):
    try:
        qb = qbit()
        data = {"version": qb.version, "torrents": [
            dict({k: x.get(k) for k in ("name", "hash", "progress", "dlspeed", "upspeed", "ratio", "state", "size",
                                        "total_size", "downloaded", "uploaded", "num_seeds", "num_leechs")},
                 donado=x["_donado"], whole=x["_whole"] and int(x.get("size") or 0) >= int(x.get("total_size") or 0) > 0)
            for x in qb_torrents(qb)], "transfer": json.loads(qb.get("/api/v2/transfer/info"))}
    except Exception as e:  # noqa: BLE001 - it is shown in the page
        data = {"error": str(e)}
    with _QBIT_STATUS["lock"]:
        if round_ == _QBIT_STATUS["round"]:  # if not, you removed one while it was being asked
            _QBIT_STATUS.update(data=data, t=time.time())


def qbit_status(wait=1.5):
    """The torrents of qBittorrent for the page. A busy qBittorrent, or one on another computer, can take a long time:
    if it does not answer soon, the page gets the last known state, and the new one the next time it asks."""
    with _QBIT_STATUS["lock"]:
        thread = _QBIT_STATUS["thread"]
        if not (thread and thread.is_alive()):
            thread = _QBIT_STATUS["thread"] = threading.Thread(target=_read_qbit_status, args=(_QBIT_STATUS["round"],), daemon=True)
            thread.start()
    thread.join(wait)
    with _QBIT_STATUS["lock"]:
        data, old = _QBIT_STATUS["data"], time.time() - _QBIT_STATUS["t"]
    if data is None:
        return {"torrents": [], "updating": True}
    if data.get("error"):
        raise RuntimeError(data["error"])
    return dict(data, updating=True) if thread.is_alive() and old > 3 else data


def forget_qbit_status(h):
    """You just removed it: it does not come back with an answer from before."""
    with _QBIT_STATUS["lock"]:
        _QBIT_STATUS.update(round=_QBIT_STATUS["round"] + 1, thread=None)
        if (_QBIT_STATUS["data"] or {}).get("torrents"):
            _QBIT_STATUS["data"] = dict(_QBIT_STATUS["data"], torrents=[x for x in _QBIT_STATUS["data"]["torrents"] if x["hash"].lower() != h])


def qbit_used():
    """Did Last Shelf already add something to qBittorrent in this installation? Then the automatic mode never moves
    somewhere else on its own: what you have there would be downloaded twice."""
    if (read_json("qbittorrent.json", {}) or {}).get("usado"):
        return True

    def old_plan():
        plan = read_json("plan.json", None) or {}
        return "metodo" not in plan and any(not x.get("piezas") for x in plan.get("torrents") or [])
    before = (os.path.exists(data_path("nombres.json")) or os.path.exists(data_path("extras_qbit.json"))
             or bool(read_json("donaciones_pendientes.json", {}))
             or any(v.get("via") == "qbit" for v in _kept_blocks().values())
             # without readable names there was no trace of what older versions sent: when in doubt, yes
             or (not config().get("nombres_legibles", True) and old_plan()))
    if before:
        mark_qbit_used()
    return before


def mark_qbit_used():
    if not (read_json("qbittorrent.json", {}) or {}).get("usado"):
        save_json("qbittorrent.json", {"usado": True})


def method(fresh=False):
    """What downloads new things: "qbittorrent" or "engine". Automatic: qBittorrent if you already used it with Last
    Shelf (even if it is closed now); if not, our own engine if it already has downloads of yours; and the first time,
    qBittorrent only if it is open and connected."""
    import motor_piezas as mp
    chosen = config().get("metodo_descarga")
    if chosen in ("engine", "qbittorrent"):
        return chosen
    if qbit_used() or not mp.available():
        return "qbittorrent"
    if _ENGINE["m"] and _ENGINE["m"].has_loose():
        return "engine"
    return "qbittorrent" if qbit_up(fresh) else "engine"


def qbit_to_read():
    """qBittorrent to see what you already have in it. With our own engine it is not required: None if it was never used
    or if it is closed. With qBittorrent as the method, it fails with its explanation, as always."""
    if method() == "qbittorrent":
        return qbit()
    if not qbit_used() or not qbit_up():
        return None
    with contextlib.suppress(RuntimeError):
        return qbit()
    return None


# ----------------------------------------------------------------------------- motor propio

_ENGINE = {"m": None, "lock": threading.Lock(), "log": []}
_TRANSFER = {"qb": None, "lock": threading.Lock(), "fallo": 0}  # qBittorrent with the session open: do not log in every 5 s


def transfer():
    """{download, upload, peers} right now (bytes/s), of the engine, your own folders and qBittorrent (only your
    categories). Cheap: the page asks for it every 5 s. No catalog; qBittorrent with 2 s at most and without failing."""
    r = {"bajada": 0, "subida": 0, "pares": 0}
    m = _ENGINE["m"]
    if m:
        with m.lock:
            hds = list(m.handles.values())
        for hd in hds:
            with contextlib.suppress(Exception):  # a torrent that is being removed does not break the header
                if hd.is_valid():
                    st = hd.status()
                    r["bajada"] += st.download_rate
                    r["subida"] += st.upload_rate
                    r["pares"] += st.num_peers
    own = _MINE["m"]
    if own:  # the books of your own folders have their own engine
        for x in own.status():
            r["bajada"] += x["down"]
            r["subida"] += x["up"]
            r["pares"] += x["peers"]
    cfg = config()
    if not (cfg.get("metodo_descarga") == "qbittorrent" or qbit_used()):
        return r  # qBittorrent is not used
    if time.time() - _TRANSFER["fallo"] < 30 or not _TRANSFER["lock"].acquire(blocking=False):
        return r  # it failed a while ago, or the previous request is not back yet
    try:
        qb = _TRANSFER["qb"] or (qbit() if _QBIT_UP["ok"] else None)  # log in only if we know that it answers
        if not qb:
            return r
        _TRANSFER["qb"] = qb
        request = urllib.request.Request(qb.url + "/api/v2/torrents/info?filter=active", headers={"Referer": qb.url})
        with qb.op.open(request, timeout=2) as resp:
            active_ones = json.loads(resp.read().decode("utf-8"))
        cat = cfg["categoria"] or "lastshelf"
        q = {"bajada": 0, "subida": 0, "pares": 0}
        for x in active_ones if isinstance(active_ones, list) else []:
            if isinstance(x, dict) and (x.get("category") or "") in (cat, cat + DONATED, cat + "-donado"):
                q["bajada"] += int(x.get("dlspeed") or 0)
                q["subida"] += int(x.get("upspeed") or 0)
                q["pares"] += int(x.get("num_seeds") or 0) + int(x.get("num_leechs") or 0)
    except Exception:  # noqa: BLE001 - closed, another password, slow or a strange answer: this time without qBittorrent
        _TRANSFER.update(qb=None, fallo=time.time())
        return r
    finally:
        _TRANSFER["lock"].release()
    return {k: r[k] + q[k] for k in r}


def md5s_of_pieces(m):
    """{btih: [md5]} of the books you are downloading in each torrent of the engine (lowercase, without the ones that
    came for free or were deleted). Empty in the donated ones."""
    is_md5 = re.compile(r"[0-9a-f]{32}").fullmatch
    out = {}
    with m.lock:
        for h, t in m.jobs.items():
            ks = set()
            if not t.get("donado"):
                ks |= {k for k, book in t["libros"].items() if not book.get("regalo")}
                ks |= {a.get("clave") for a in (t.get("archivos") or {}).values()
                       if not a.get("extra") and a.get("estado") != "borrado"}
                ks |= set((t.get("pedido") or {}).get("claves") or [])
            out[h] = sorted({str(k).lower() for k in ks if k and is_md5(str(k).lower())})
    return out


def _log_engine(txt):
    _ENGINE["log"].append(time.strftime("%H:%M ") + str(txt))
    del _ENGINE["log"][:-200]


def pieces_folder():
    c = config()
    return c.get("carpeta_piezas") or (os.path.join(c["carpeta"], "LastShelf") if c.get("carpeta") else
                                        os.path.join(os.path.expanduser("~"), "LastShelf"))


def engine_folder():
    """Where our own engine leaves loose files and whole torrents."""
    return config().get("carpeta") or pieces_folder()


_SPARSE = {}  # folder -> can it hold huge, mostly empty files?


def _holds_sparse(folder):
    """A package can be 3 TB and we only write a few pieces of it. Where empty space is not free (FAT, exFAT,
    some network drives) the whole size would be reserved, so those drives are not used for pieces."""
    if folder in _SPARSE:
        return _SPARSE[folder]
    ok = False
    try:
        os.makedirs(folder, exist_ok=True)
        if os.name == "nt":
            import ctypes
            flags, root = ctypes.c_ulong(), ctypes.create_unicode_buffer(1024)
            k = ctypes.windll.kernel32
            ok = bool(k.GetVolumePathNameW(folder, root, 1024)
                      and k.GetVolumeInformationW(root.value, None, 0, None, None, ctypes.byref(flags), None, 0)
                      and flags.value & 0x40)
        else:
            test = os.path.join(folder, ".lastshelf_sparse")
            try:
                with open(test, "wb") as fh:
                    fh.seek(64 * 1024 ** 2)
                    fh.write(b"1")
                    fh.flush()
                    os.fsync(fh.fileno())
                ok = os.stat(test).st_blocks * 512 < 8 * 1024 ** 2
            finally:
                os.remove(test)
    except OSError:
        return False  # not connected right now: ask again next time
    _SPARSE[folder] = ok
    if not ok:
        _log_engine(f"{folder}: that drive can't hold package pieces, so they stay in {data_path('piezas')}.")
    return ok


def pieces_root():
    """Where the pieces of packages are kept: "pieces" in your download folder, or the app's data if you did not
    choose one (or if that drive is not suitable)."""
    base = config().get("carpeta")
    if not base:
        return ""
    folder = os.path.join(base, "pieces")
    return folder if _holds_sparse(folder) else ""


def _check_folder(folder, needed=0):
    """Before starting: that it can be written there and that it fits."""
    trial = os.path.join(folder, ".lastshelf_prueba")
    try:
        os.makedirs(folder, exist_ok=True)
        with open(trial, "wb") as fh:
            fh.write(b"1")
        os.remove(trial)
        free = shutil.disk_usage(folder).free
    except OSError:
        raise RuntimeError(f"No puedo escribir en la carpeta {folder}. Elige otra en Ajustes.")
    if needed > free:
        raise RuntimeError(f"No cabe en {folder}: hacen falta {core.human(needed)} y quedan {core.human(free)} libres.")
    return free


def _check_settings(c, before):
    """What you wrote in Settings, before saving it: a folder that cannot be used or an address that is not one would fail
    later, when nobody is looking at Settings. Only what changed: a drive can be unplugged while you change something else."""
    for k, scheme in (("servidor", "https://"), ("qbit_url", "http://")):
        c[k] = " ".join(x if "://" in x else scheme + x for x in str(c[k] or "").split())
        for x in c[k].split() if c[k] != before[k] else ():
            if not re.fullmatch(r"https?://[^/\s]+(/\S*)?", x):
                raise ValueError(f"No es una dirección: {x}")
    by_engine = lambda: c["metodo_descarga"] == "engine" or c["metodo_descarga"] == "auto" and method() == "engine"
    for k in ("carpeta", "carpeta_piezas"):
        c[k] = str(c[k] or "").strip().strip('"')
        # with qBittorrent, the folder of the books is the one it sees: it can be in another computer
        if c[k] and c[k] != before[k] and (k == "carpeta_piezas" or by_engine()):
            if not os.path.isabs(c[k]):
                raise ValueError("Escribe la ruta completa de la carpeta.")
            _check_folder(c[k])


_RENAMING = {"lock": threading.Lock(), "pedido": False, "t": 0}


def extras_to_remove():
    """The extra books of our own engine that can be removed, without the ones you chose later, by hand or with a rule, and
    without the ones you share from your folders. Not in qBittorrent: there we cannot be sure that what you share does not
    need them."""
    m = _ENGINE["m"]
    if m is None:
        return []
    lists, plan = read_json("listas.json", {}), read_json("plan.json", None) or {}
    want = {k.lower() for k in lists.get("quiero", {})}
    for x in plan.get("torrents") or []:
        want |= {str(k).lower() for k in x.get("claves") or []} | {str(b.get("md5")).lower() for b in x.get("libros") or []}
        names = x.get("nombres") or []
        want |= {(core.key_of(n) or n).lower() for n in names}
    own = _MINE["m"]
    shared = {os.path.normcase(os.path.realpath(p)) for p in own.paths()} if own else set()
    _load_records()
    rules, out = core.Rules(PLANS.final_rules()), []  # the plan in sight can be only one part of what they ask for
    for x in m.extras():
        key = (x["clave"] or "").lower()
        md5 = key if re.fullmatch(r"[0-9a-f]{32}", key) else str((_MY["meta"].get(x["clave"]) or {}).get("md5") or "").lower()
        if not md5 and want or {key, md5, os.path.basename(x["ruta"]).lower()} & want:
            continue  # yours, or it cannot be told
        if rules.may_ask_for(dict(_MY["meta"].get(x["clave"]) or {}, md5=md5 or None)):
            continue
        if os.path.normcase(os.path.realpath(x["ruta"])) not in shared:
            out.append(x)
    return out


def extras_state():
    xs = [x for x in extras_to_remove() if os.path.isfile(x["ruta"])]
    return {"n": len(xs), "bytes": sum(x["tam"] for x in xs)}


def task_remove_extras(t):
    m, xs = _ENGINE["m"], [x for x in extras_to_remove() if os.path.isfile(x["ruta"])]
    r = t.data = {"done": 0, "total": len(xs), "removed": 0, "bytes": 0, "kept": 0}
    try:
        for x in xs:
            if t.stop.is_set():
                break
            freed = m.remove_extra(x["h"], x["id"])
            r["done"] += 1
            r["kept" if freed is None else "removed"] += 1
            r["bytes"] += freed or 0
    finally:
        if r["removed"]:
            m._save()


def _rename_soon():
    """The engine says that it finished files: they get a readable name in the background, all at once."""
    _RENAMING["t"] = time.time()
    if not config().get("nombres_legibles", True) or _RENAMING["pedido"]:
        return
    _RENAMING["pedido"] = True

    def work():
        t0 = time.time()
        while time.time() - _RENAMING["t"] < 4 and time.time() - t0 < 120:  # they finish in batches: wait until they stop
            time.sleep(1)
        _RENAMING["pedido"] = False
        try:
            rename_engine_files(_log_engine)
        except Exception as e:  # noqa: BLE001 - the books stay with their old name, and the log says why
            traceback.print_exc()
            _log_engine(f"No pude poner nombres legibles: {type(e).__name__}: {e}")
    threading.Thread(target=work, daemon=True).start()


def engine(create=True):
    """The piece engine (it starts by itself the first time it is needed)."""
    import motor_piezas as mp
    with _ENGINE["lock"]:
        if _ENGINE["m"] is None and create:
            if not mp.available():
                raise RuntimeError("Falta libtorrent: instala con «pip install libtorrent»."
                                   if config().get("metodo_descarga") == "engine" else
                                   "Para bajar libros de dentro de paquetes falta libtorrent: "
                                   "abre una terminal y ejecuta «pip install libtorrent».")
            c = config()

            def name(book):
                ext = core.file_ext(book.get("extension"))
                return readable_name(book, ext) or f"{book['md5']}.{ext}"

            def neighbors(path, ranges):
                if not config().get("extras", True):
                    return []
                return ask_server("/api/neighbors", {"ruta": path, "rangos": ranges}, timeout=60)["libros"]

            def want_extra(key):
                return bool(config().get("extras", True)) and \
                    (key or "").lower() not in {k.lower() for k in read_json("listas.json", {}).get("no_quiero", {})}

            _ENGINE["m"] = mp.Engine(data_path("piezas"), pieces_folder(), int(c.get("puerto_piezas") or 6891),
                                   name_for=name, log=_log_engine, neighbors=neighbors,
                                   key_of=core.key_of, want_extra=want_extra, on_finished=_rename_soon,
                                   pieces_root=pieces_root)
            _log_engine("Motor de piezas encendido.")
        return _ENGINE["m"]


def _free_for_books():
    """Bytes we may still fill: what is free minus a margin and minus what is already on its way. None if unknown."""
    folder = config().get("carpeta") or pieces_folder()
    probe = folder
    while probe and not os.path.isdir(probe) and os.path.dirname(probe) != probe:
        probe = os.path.dirname(probe)
    remote = method() == "qbittorrent" and urllib.parse.urlparse(config()["qbit_url"]).hostname not in ("127.0.0.1", "localhost", "::1")
    try:
        if remote or not os.path.isdir(probe):
            raise OSError
        d = shutil.disk_usage(probe)
        free, margin = d.free, max(10 * 1024 ** 3, d.total // 20)
    except OSError:  # qBittorrent on another machine: it knows how much is left there
        qb = qbit_to_read()
        if not qb:
            return None
        free = json.loads(qb.get("/api/v2/sync/maindata")).get("server_state", {}).get("free_space_on_disk")
        if free is None:
            return None
        margin = 20 * 1024 ** 3
    return max(0, free - margin - sum(left for _, left in _unfinished()))


def _unfinished():
    """[(hash, bytes left)] of the torrents of this plan that are still downloading."""
    sent, out = set(PLANS.sent()), []
    if not sent:
        return out
    m = _ENGINE["m"]
    seen = set()
    if m:
        for x in m.status()["torrents"]:
            if x["btih"] in sent:
                seen.add(x["btih"])
                if x["listos"] < x["libros"] or not x["libros"]:
                    out.append((x["btih"], max(0, x["quiero_bytes"] - x["tengo_bytes"])))
    qb = qbit_to_read()
    if qb:
        for x in json.loads(qb.get("/api/v2/torrents/info")):
            h = x["hash"].lower()
            if h in sent and h not in seen and x.get("progress", 0) < 1:
                out.append((h, int(x.get("amount_left") or 0)))
    return out


def task_download(t, max_torrents, only=None):
    """Sends the plan to download, and stops the books that you took out of your list while it was being sent."""
    plan = read_json("plan.json", None) or {}
    try:
        _send_plan(t, max_torrents, only)
    finally:
        for md5 in _not_wanted_meanwhile(plan):
            _no_error(stop_book, md5)


def _send_plan(t, max_torrents, only=None):
    plan = read_json("plan.json", None)
    if not plan:
        raise RuntimeError("Primero calcula el plan.")
    if plan.get("reglas") != PLANS.final_rules():
        raise RuntimeError("Tus reglas o listas cambiaron desde que calculaste el plan: vuelve a calcularlo.")
    c = config()
    every = plan["torrents"] if only is None else [x for x in plan["torrents"] if (x.get("btih") or "").lower() in only]
    if max_torrents:  # "start with the first N": the first N of the plan, packages included, wherever they go
        every = [x for x in every if x.get("btih")][:max_torrents]
    by_pieces = [x for x in every if x.get("piezas") and x.get("libros")]
    normal = dict(plan, torrents=[x for x in every if not x.get("piezas")])
    if by_pieces:
        m = engine()
        n = sum(m.add(x) for x in by_pieces)
        t.write(f"Motor de piezas: {n} libro(s) de {len(by_pieces)} paquete(s). Bajará solo sus piezas, "
                   f"los dejará en {pieces_folder()} y compartirá esas piezas mientras Last Shelf esté abierto.")
    if not normal["torrents"]:
        t.data = {"listos": [], "pendientes": []}
        return
    qb, for_engine = _split_by_method(t, normal["torrents"])
    if for_engine:
        _download_with_engine(t, for_engine)
        normal["torrents"] = [x for x in normal["torrents"] if x not in for_engine]
        if not normal["torrents"]:
            return
    t.write(f"Conectado a qBittorrent {qb.version}.")
    mark_qbit_used()
    ready, pending = _choose(qb, normal, 15, t.write, t.stop)
    if pending and not t.stop.is_set():
        _choose_later(normal)
    t.data = {"listos": ready + (t.data or {}).get("listos", 0), "pendientes": pending + (t.data or {}).get("pendientes", 0)}
    if c.get("nombres_legibles", True):
        try:
            rename_qbit_files(t.write)
        except Exception as e:  # noqa: BLE001 - do not break the download for this
            t.write(f"No pude poner nombres legibles: {e}")
    t.write("qBittorrent bajará solo lo elegido y después lo seguirá compartiendo mientras esté abierto.")


PLANS = Plans(read_json, save_json, data_path, config, ask_server, _free_for_books, _unfinished, task_download)


def _split_by_method(t, torrents):
    """Which torrents go to our own engine and which to qBittorrent. Each torrent stays where it already was: it is not
    moved or downloaded twice. Returns (qbit or None, the ones for the engine)."""
    if method(True) == "qbittorrent":
        m = _ENGINE["m"]
        already = [x for x in torrents if m and m.is_loose(x.get("btih"))]
        return (qbit() if len(already) < len(torrents) else None), already
    qb = qbit_to_read()
    in_qbit = {x["hash"].lower() for x in json.loads(qb.get("/api/v2/torrents/info"))} if qb else set()
    already = [x for x in torrents if (x.get("btih") or "").lower() in in_qbit]
    if already:
        t.write(f"{len(already)} torrent(s) ya los tienes en qBittorrent: se quedan ahí.")
    return qb, [x for x in torrents if x not in already]


def _not_wanted_meanwhile(plan):
    """The books of this plan that you took out of your list after it was made."""
    asked = {str(m).lower() for r in (plan.get("reglas") or {}).get("siempre") or [] for m in r.get("md5") or []}
    now = {str(m).lower() for r in PLANS.final_rules()["siempre"] for m in r.get("md5") or []}
    return asked - now


# The torrents in qBittorrent whose list of files has not come yet. They are stopped, and their books are chosen when it
# comes: nobody has to wait for them, and other books can be downloaded in the meantime.
_LATER, _CHOOSING = {}, threading.Lock()


def _choose(qb, plan, wait, write, stop=None):
    c = config()
    with _CHOOSING:
        return core.add_plan(plan, qb, c["carpeta"] or None, c["categoria"] or "lastshelf", None, wait, write, stop,
                             known=read_json("nombres.json", {}), unchosen=read_json("unchosen.json", []),
                             save_unchosen=lambda s: save_json("unchosen.json", sorted(s)))


def _choose_later(plan):
    unchosen = set(read_json("unchosen.json", []))
    _LATER.update({x["btih"].lower(): (x, plan) for x in plan["torrents"] if (x.get("btih") or "").lower() in unchosen})
    if _LATER and not any(th.name == "choose later" for th in threading.enumerate()):
        def work():
            while _LATER:
                time.sleep(10)
                _no_error(_choose_now)
        threading.Thread(target=work, name="choose later", daemon=True).start()


def _choose_now():
    qb, unchosen = qbit(), set(read_json("unchosen.json", []))
    states = {x["hash"].lower(): x.get("state") or "" for x in json.loads(qb.get("/api/v2/torrents/info"))}
    ready = []
    for h, (x, plan) in list(_LATER.items()):
        gone = _not_wanted_meanwhile(plan)
        keys = [k for k in x.get("claves") or [] if k not in gone]
        if h not in states or h not in unchosen or not (keys or x.get("nombres") or x.get("contenedor")):
            _LATER.pop(h, None)  # you removed it, it was chosen in another download, or you no longer want its books
        elif "meta" not in states[h].lower() and qb.files(h):
            ready.append(dict(x, claves=keys))
            _LATER.pop(h, None)
    if ready:
        _choose(qb, {"torrents": ready}, 15, lambda line: TASK.write(line) if line.startswith("  ") else None)
        if config().get("nombres_legibles", True):
            rename_qbit_files(lambda line: None)


def _download_with_engine(t, torrents):
    """Loose files with our own engine. It waits a moment for the lists of files to tell you what it found; what is missing
    goes on by itself in the background, so that a torrent without people does not hold back other books."""
    folder = engine_folder()
    torrents = [x for x in torrents if x.get("btih") and x.get("magnet")]
    _check_folder(folder, sum(x.get("bytes") or 0 for x in torrents))
    m = engine()
    waiting = {}
    for x in torrents:
        if t.stop.is_set():
            break
        if x.get("contenedor"):
            m.add_whole(x["ruta"], x["btih"], x["magnet"], folder)
        else:
            m.add_files(x["ruta"], x["btih"], x["magnet"], x.get("claves"), x.get("nombres"), folder)
        waiting[x["btih"].lower()] = x["ruta"].rsplit("/", 1)[-1]
    t.write(f"El motor de Last Shelf bajará solo lo elegido a {folder}.")
    t.write(f"Esperando la lista de archivos de {len(waiting):,} torrents (puede tardar unos minutos)...")
    limit, ready = time.time() + 10, 0
    while waiting and time.time() < limit and not t.stop.is_set():
        for h in list(waiting):
            r = m.resolved(h)
            if r is None:
                continue
            name = waiting.pop(h)
            if r[0]:
                ready += 1
                t.write(f"  ok {name}: {r[0]:,} de {r[1]:,} archivos ({core.human(r[2])})")
            else:
                t.write(f"  ! {name}: el libro no está dentro de este torrent "
                           "(el catálogo de AA se equivoca a veces); no se baja nada de él.")
        if waiting:
            time.sleep(1)
    t.write(f"Listos: {ready:,}." + (f" Sin lista de archivos todavía: {len(waiting):,} (el motor los sigue buscando solo)."
                                         if waiting else ""))
    t.data = {"listos": ready, "pendientes": len(waiting)}
    t.write("Se baja en segundo plano y después se sigue compartiendo mientras Last Shelf esté abierto.")


# --- share the books you already have ---------------------------------------------
# You add your folders in My books and turn this on. First a look ("scan") that shares nothing: which of your books are
# in a torrent, how much of them can be shared as they are, and how much would have to be downloaded so that the rest
# can be shared too (see share_mine.py). Then you decide. Once on, it looks again every day for new books.
_MINE = {"m": None, "lock": threading.Lock()}


def mine(create=False):
    import motor_piezas as mp
    with _MINE["lock"]:
        c = config()
        if _MINE["m"] is None and (create or c.get("share_mine")):
            if not mp.available():
                raise RuntimeError("Falta libtorrent: instala con «pip install libtorrent».")
            import share_mine
            folder = c.get("share_mine_folder")
            if not folder:  # next to your downloads: the edges can take some GB
                folder = os.path.join(c["carpeta"], "shared-edges") if c.get("carpeta") else data_path("mine")
                set_config(share_mine_folder=folder)
            _MINE["m"] = share_mine.ShareMine(folder, int(c.get("puerto_piezas") or 6891) + 1, log=_log_engine)
        return _MINE["m"]


def _my_loose_books(t):
    """{md5: path} of the books in your folders that nothing is sharing yet. Reads the new files to know their md5."""
    m = mine()
    shared = {os.path.normpath(p) for p in (m.paths() if m else ())}
    whole, folders = [], read_json("carpetas.json", [])
    taken = {x["ruta"] for x in library.from_engine(_ENGINE["m"], whole)}
    with contextlib.suppress(Exception):
        taken |= {x["ruta"] for x in _from_qbittorrent([], whole, False)}
    skip, loose = _whole_paths(whole, folders)
    books, out, shown = library.from_folders(folders, taken | loose, [], skip=[config()["calibre_folder"], *skip]), {}, 0
    for i, b in enumerate(books):
        if t.stop.is_set():
            raise RuntimeError("stopped")
        if time.time() - shown > 1:
            t.data, shown = {"mine": {"step": "read", "done": i, "of": len(books)}}, time.time()
        md5 = file_md5(b["ruta"], b["_st"])
        if md5 and os.path.normpath(b["ruta"]) not in shared:
            out.setdefault(md5, b["ruta"])
    return out, len(books), len(shared)


def _my_torrents(t, md5s):
    """The torrents where the catalog says those books are, as loose files."""
    out, md5s = {}, sorted(md5s)
    for i in range(0, len(md5s), 10_000):
        skip = []
        while not t.stop.is_set():
            t.data = {"mine": {"step": "find", "done": i, "of": len(md5s)}}
            try:
                plan = PLANS.ask(t, {"reglas": {"incluir": [], "excluir": [], "siempre": [{"md5": md5s[i:i + 10_000]}]},
                                     "contenedores": False, "piezas": False, **({"skip": skip} if skip else {})})
            except Stopped:
                raise RuntimeError("stopped")
            for x in plan["torrents"]:
                h = (x.get("btih") or "").lower()
                if core.torrent_id(h, x.get("magnet")) and not x.get("contenedor") and not x.get("piezas"):
                    old = out.setdefault(h, dict(x, claves=[], nombres=[]))
                    old["claves"] = sorted({*old["claves"], *(x.get("claves") or ())})
                    old["nombres"] = sorted({*old["nombres"], *(x.get("nombres") or ())})
            skip += [x["btih"] for x in plan["torrents"] if x.get("btih")]
            if not plan["resumen"].get("part") or not plan["torrents"]:
                break
    return out


def _my_files_in(ti, x, books, by_size):
    """{index in the torrent: path of your file}. By the md5 in its name; if it has none, by its exact size, when only
    one of your books has it. A wrong guess is harmless: libtorrent checks the content before sharing anything."""
    keys, names, fs, out = {k.lower() for k in x["claves"]}, set(x["nombres"]), ti.files(), {}
    for i in range(fs.num_files()):
        name = fs.file_path(i).replace("\\", "/")
        key = (core.key_of(name) or "").lower()
        if key not in keys and os.path.basename(name) not in names:
            continue
        path = books.get(key) or (by_size[fs.file_size(i)][0] if len(by_size.get(fs.file_size(i), ())) == 1 else None)
        if path:
            out[i] = path
    return out


def _torrent_info(h):
    """The data of a torrent, from the catalog. Kept while the scan is waiting for your decision. None if the catalog does
    not have it; NoAnswer if the catalog did not answer after several tries."""
    h = core.torrent_id(h)
    if not h:
        return None
    path = os.path.join(data_path("mine_scan"), h + ".info")
    with contextlib.suppress(OSError):
        with open(path, "rb") as fh:
            return fh.read()
    waits, silent = [5, 20, 60, 120, 200, 200], 0  # the catalog gives 600 every 10 minutes: wait, do not leave it out
    while True:
        try:
            info = ask_server(f"/api/torrent-info?btih={h}", as_bytes=True, timeout=20)
            break
        except NoAnswer:
            silent += 1
            if silent == 4:
                raise
            wait = 2 * silent
        except RuntimeError as e:
            if "too many" not in str(e) or not waits:
                return None
            wait = waits.pop(0)
        if TASK.stop.wait(wait):
            return None
    import hashlib
    if hashlib.sha1(info).hexdigest() != h:
        return None  # not the data of that torrent
    os.makedirs(data_path("mine_scan"), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(info)
    return info


def _ahead(work, items, n=4):
    """work(item) of each one, in order, with the next ones already on their way. An error comes as the result."""
    from concurrent.futures import ThreadPoolExecutor
    pool, items, going = ThreadPoolExecutor(n), iter(items), []
    try:
        while True:
            going += [pool.submit(work, x) for x in itertools.islice(items, n - len(going))]
            if not going:
                return
            first = going.pop(0)
            yield first.exception() or first.result()
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def task_scan_mine(t):
    """What would happen if you shared your folders. It shares nothing and changes nothing."""
    import share_mine as sm
    if not read_json("carpetas.json", []):
        raise RuntimeError("Add a folder first.")
    books, total, shared = _my_loose_books(t)
    torrents = _my_torrents(t, books) if books else {}
    by_size = {}
    for path in books.values():
        with contextlib.suppress(OSError):
            by_size.setdefault(os.path.getsize(path), []).append(path)
    pieces, hashes = {}, sorted(torrents)
    for i in range(0, len(hashes), 5000):
        pieces.update(ask_server("/api/piece-sizes", {"torrents": hashes[i:i + 5000]}))
    size = {m: os.path.getsize(p) for m, p in books.items() if os.path.exists(p)}
    # the ones closest to disappearing first, then the ones where you have more. When there is no room for more, the
    # rest are only counted: with a big library there are thousands, and their data is not small
    hashes.sort(key=lambda h: (torrents[h].get("seeders") or 0, -sum(size.get(k.lower(), 0) for k in torrents[h]["claves"])))
    room = max(0, sm.MAX_TORRENTS - (len(mine().jobs) if mine() else 0))

    def fits(h):  # worth asking for its data? Not if none of your books fills a piece
        plen, sizes = pieces.get(h), [size[k.lower()] for k in torrents[h]["claves"] if k.lower() in size]
        return bool(plen) and not (plen > sm.SMALL_PIECE and sizes and max(sizes) * sm.MAX_RATIO < plen and sum(sizes) < plen)
    chosen, small, left_out, silent = [], 0, 0, 0
    data = _ahead(_torrent_info, [h for h in hashes if fits(h)])
    for n, h in enumerate(hashes):
        if t.stop.is_set():
            raise RuntimeError("stopped")
        if len(chosen) >= room:
            left_out += len(torrents[h]["claves"])
            continue
        t.data = {"mine": {"step": "torrents", "done": n, "of": len(hashes)}}
        x = torrents[h]
        if not fits(h):
            small += sum(k.lower() in size for k in x["claves"]) if pieces.get(h) else 0
            continue
        info = next(data)
        if isinstance(info, NoAnswer):
            silent += 1
            if silent == 20 and not chosen:  # there is no connection: do not spend hours finding out
                raise info
            continue
        if isinstance(info, Exception):
            raise info
        if not info:
            continue
        ti = sm.torrent_from(info, h)
        files = _my_files_in(ti, x, books, by_size)
        whole, want = sm.edges(ti, set(files))
        if not whole and not want:
            small += len(files)
            continue
        chosen.append({"btih": h, "magnet": x["magnet"], "name": x["ruta"].rsplit("/", 1)[-1], "files": files,
                       "now": sm.piece_bytes(ti, whole), "edges": sm.piece_bytes(ti, want), "seeders": x.get("seeders") or 0})
    data.close()
    summary = {"step": "ready", "books": total, "shared": shared, "torrents": len(chosen), "silent": silent,
               "can": sum(len(x["files"]) for x in chosen), "now": sum(x["now"] for x in chosen),
               "edges": sum(x["edges"] for x in chosen), "small": small, "left_out": left_out, "t": int(time.time())}
    save_json("share_scan.json", {"summary": summary, "torrents": chosen})
    t.data = {"mine": summary}


def task_start_mine(t):
    """Shares what the last scan found."""
    scan = read_json("share_scan.json", {})
    whole = scan.get("torrents") or []
    if not whole:
        raise RuntimeError("There is nothing to share in your folders.")
    set_config(share_mine=True)
    m = mine(create=True)
    _check_folder(m.dir, sum(x["edges"] for x in whole))
    for n, x in enumerate(whole):
        t.data = {"mine": {"step": "start", "done": n, "of": len(whole)}}
        info = _torrent_info(x["btih"])
        if info:
            m.add(x["btih"], info, x["magnet"], x["files"], x["name"])
    save_json("share_scan.json", {"summary": dict(scan["summary"], step="sharing")})
    shutil.rmtree(data_path("mine_scan"), ignore_errors=True)
    t.data = {"mine": {"step": "sharing"}}


def stop_mine():
    """Stops sharing them. Your books stay where they are."""
    m = mine()
    set_config(share_mine=False)
    with _MINE["lock"]:
        _MINE["m"] = None
    if m:
        m.remove_all()
        m.close()
    with contextlib.suppress(OSError):
        os.remove(data_path("share_scan.json"))


def mine_state():
    m = mine()
    s = m.status() if m else []
    return {"on": bool(m), "scan": read_json("share_scan.json", {}).get("summary"), "folders": len(read_json("carpetas.json", [])),
            "books": sum(x["books"] for x in s), "torrents": len(s), "shared": sum(x["shared"] for x in s),
            "checking": sum(x["checking"] for x in s), "edges_left": sum(x["edges_left"] for x in s),
            "up": sum(x["up"] for x in s), "down": sum(x["down"] for x in s), "uploaded": sum(x["uploaded"] for x in s),
            "peers": sum(x["peers"] for x in s), "missing": sum(x["missing"] for x in s)}


def _follow_mine():
    """Once a day: new books in your folders?"""
    while True:
        time.sleep(600)
        with contextlib.suppress(Exception):
            last = (read_json("share_scan.json", {}).get("summary") or {}).get("t") or 0
            if config().get("share_mine") and time.time() - last > 86400 and not TASK.active:
                def both(t):
                    task_scan_mine(t)
                    if read_json("share_scan.json", {}).get("torrents"):
                        task_start_mine(t)
                TASK.start("Share my folders", both)


def _kept_blocks():
    """Blocks you keep: {"btih:block": {"de" (of how many), "via": "qbit"|"motor" (engine), "bytes"}}."""
    g = read_json("bloques_donados.json", {})
    for k, v in list(g.items()):
        if isinstance(v, list):  # the format before: btih -> [block, of how many]
            del g[k]
            g[f"{k}:{v[0]}"] = {"de": v[1], "via": "qbit", "bytes": 0}
    return g


def task_donate(t, gb):
    """Donates space: the server shares out the rarest torrents among all the donors. If a torrent fits whole, it goes
    COMPLETE (to qBittorrent or to our own engine); if not, you get a block of ~1 GB (another donor has another one)."""
    import motor_piezas as mp
    c = config()
    cat = (c["categoria"] or "lastshelf") + DONATED
    with_qbit = method(True) == "qbittorrent"
    qb = qbit_to_read()
    # The server only hears about the torrents that Last Shelf handles. The rest of your qBittorrent stays here: it is
    # only compared with what the server offers.
    in_qbit = json.loads(qb.get("/api/v2/torrents/info")) if qb else []
    ours = {(c["categoria"] or "lastshelf") + suf for suf in ("", DONATED, "-donado")}
    have = [x["hash"].lower() for x in in_qbit if x.get("category") in ours]
    have += [x["hash"].lower() for x in _no_error(_outside_to_count, qb) or ()]  # if you said yes: so as not to get them again
    mine_too = {x["hash"].lower() for x in in_qbit}
    kept = _kept_blocks()
    already = sum(x["size"] for x in json.loads(qb.get(f"/api/v2/torrents/info?category={urllib.parse.quote(cat)}"))) if qb else 0
    m = _ENGINE["m"] if with_qbit else engine()
    if m:  # what you removed from the engine does not count
        kept = {k: v for k, v in kept.items() if v.get("via") != "motor" or k.split(":")[0] in m.jobs}
        for k, v in kept.items():  # the ones you added as whole torrents had no size
            if v.get("via") == "motor" and not v.get("bytes"):
                v["bytes"] = m.size_of(k.split(":")[0])
        have += [h for h in list(m.jobs) if not with_qbit or m.is_loose(h)]
    already += sum(v.get("bytes") or 0 for v in kept.values() if v.get("via") == "motor")
    budget = int(float(gb) * 1024 ** 3) - already
    if budget <= 0:
        t.write(f"Ya donas {core.human(already)}: no cabe nada más en {gb} GB.")
        return
    if not with_qbit:
        where = os.path.join(engine_folder(), "donated")
        free = min(_check_folder(where), _check_folder(pieces_root() or data_path("piezas"))) - 1024 ** 3  # 1 GB to spare
        if budget > free:
            t.write(f"En tu disco solo quedan {core.human(max(0, free))} para prestar: uso eso.")
            budget = free
            if budget <= 0:
                return
    r = ask_server("/api/donate", {"bytes": budget, "tengo": sorted(set(have)), "skip": c["donate_skip"]}, timeout=60)
    r["torrents"] = [x for x in r["torrents"] if core.torrent_id(x.get("btih"), x.get("magnet")) and x["btih"].lower() not in mine_too]
    r["bytes"] = sum(x["bytes"] for x in r["torrents"])
    if not r["torrents"]:
        t.write("No encontré torrents que quepan en ese espacio.")
        return
    t.write(f"Te tocan {len(r['torrents'])} pedazo(s), {core.human(r['bytes'])} en total, "
               f"de los torrents con menos seeders:")
    folder = os.path.join(c["carpeta"], "donated") if c["carpeta"] else ""
    with_engine = not with_qbit or bool(config().get("piezas", True)) and mp.available()
    for x in r["torrents"]:
        if t.stop.is_set():
            break
        name = x["ruta"].rsplit("/", 1)[-1]
        k = f"{x['btih'].lower()}:{x.get('bloque', 0)}"
        if x.get("de", 1) > 1:  # a block: a stretch of bytes of the torrent
            if with_engine:  # the piece engine downloads just that stretch, even if it is part of a giant file
                engine().donate_range(x["ruta"], x["btih"], x["magnet"], x["bloque"], x["inicio"], x.get("fin"))
                via = "motor"
            else:  # without the engine: qBittorrent with the files of that stretch (if they are not giant)
                qb.add(x["magnet"], folder, cat)
                pending = read_json("donaciones_pendientes.json", {})
                pending[x["btih"].lower()] = [x["inicio"], x.get("fin"), x["bytes"]]
                save_json("donaciones_pendientes.json", pending)
                via = "qbit"
            t.write(f"  {name} · bloque {x['bloque'] + 1} de {x['de']} · {core.human(x['bytes'])} · {x['seeders']} seeders")
        elif not with_qbit:
            m.add_whole(x["ruta"], x["btih"], x["magnet"], where, donated=True)
            via = "motor"
            t.write(f"  {name} · completo · {core.human(x['bytes'])} · {x['seeders']} seeders")
        else:
            data = {"urls": x["magnet"], "category": cat}
            if folder:
                data["savepath"] = folder
            qb.post("/api/v2/torrents/add", data)
            via = "qbit"
            t.write(f"  {name} · completo · {core.human(x['bytes'])} · {x['seeders']} seeders")
        kept[k] = {"de": x.get("de", 1), "via": via, "bytes": x["bytes"], "ruta": x["ruta"]}
    save_json("bloques_donados.json", kept)
    if not with_qbit:
        t.data = r
        t.write(f"Listo. Los baja y comparte el motor de Last Shelf (los completos, en {where}) mientras lo tengas "
                   "abierto. Míralo en thelastshelf.org/map. ¡Gracias!")
        return
    mark_qbit_used()
    if read_json("donaciones_pendientes.json", {}):
        t.write("Esperando los metadatos de los bloques para marcar solo sus archivos…")
        for _ in range(36):  # up to 3 minutes here; what is missing is finished later by itself
            if t.stop.is_set() or not _finish_blocks(qb):
                break
            time.sleep(5)
    t.data = r
    t.write(f"Listo. Los completos van a qBittorrent (categoría «{cat}»); los bloques los baja "
               f"{'el motor de piezas de Last Shelf' if with_engine else 'qBittorrent'}. Todo se comparte "
               f"mientras lo tengas abierto. Míralo en thelastshelf.org/map. ¡Gracias!")


def seed_whole(magnet, btih):
    """Shares a WHOLE torrent (all its books). If you already had it with only some files, it marks the rest; if not, it
    adds it complete in the category of donated ones."""
    if not magnet.startswith("magnet:?"):
        raise ValueError("magnet inválido")
    btih = (btih or "").lower()
    found = re.search(r"btih:([0-9a-fA-F]{40})", magnet)
    h, m = (found.group(1).lower() if found else btih), _ENGINE["m"]
    c = config()
    qb = None if m and m.is_loose(h) else qbit() if method(True) == "qbittorrent" else qbit_to_read()
    have = {x["hash"].lower(): x for x in json.loads(qb.get("/api/v2/torrents/info"))} if qb else {}
    if btih not in have and (not qb or method() == "engine"):
        folder = os.path.join(engine_folder(), "donated")
        _check_folder(folder)
        name = (urllib.parse.parse_qs(magnet.partition("?")[2]).get("dn") or [h])[0]
        new = engine().add_whole(name, h, magnet, folder, donated=True)
        kept = _kept_blocks()
        kept.setdefault(f"{h}:0", {"de": 1, "via": "motor", "bytes": 0})
        save_json("bloques_donados.json", kept)
        return {"ok": True, "ya": not new}
    mark_qbit_used()
    if btih and btih in have:
        files = json.loads(qb.get(f"/api/v2/torrents/files?hash={btih}"))
        ids = [str(f.get("index", i)) for i, f in enumerate(files) if not f.get("priority")]
        if ids and have[btih].get("category") == (c["categoria"] or "lastshelf"):
            adopted = read_json("adopted.json", {})  # one entry in My Books from now on, next to the books you had chosen
            adopted.setdefault(btih, [f.get("index", i) for i, f in enumerate(files) if f.get("priority")])
            save_json("adopted.json", adopted)
        if ids:
            qb.post("/api/v2/torrents/filePrio", {"hash": btih, "id": "|".join(ids), "priority": "1"})
        return {"ok": True, "ya": True, "marcados": len(ids)}
    data = {"urls": magnet, "category": (c["categoria"] or "lastshelf") + DONATED}
    if c["carpeta"]:
        data["savepath"] = os.path.join(c["carpeta"], "donated")
    qb.post("/api/v2/torrents/add", data)
    m = re.search(r"btih:([0-9a-fA-F]{40})", magnet)
    if m:
        kept = _kept_blocks()
        kept[f"{m.group(1).lower()}:0"] = {"de": 1, "via": "qbit", "bytes": 0}
        save_json("bloques_donados.json", kept)
    return {"ok": True, "ya": False}


def _report_blocks(inst):
    """For the map of the website: which blocks you keep and how much of them you have. Anonymous (id of the
    installation); your nickname is only shown if you turned on being on the board of guardians."""
    kept = _kept_blocks()
    if not kept:
        return
    there = {}
    if method() == "qbittorrent" or any(v.get("via") != "motor" for v in kept.values()):
        there = {x["hash"].lower(): x for x in json.loads(qbit().get("/api/v2/torrents/info"))}
    m = _ENGINE.get("m")
    blocks = []
    for k, v in list(kept.items()):
        h, b = k.split(":")
        if v.get("via") == "motor":
            if not m:
                continue  # the engine has not started yet: we do not know how much there is
            if h not in m.jobs:
                del kept[k]  # you removed it
                continue
            prog = (m.progress(h) if v["de"] == 1 else m.ranges_progress(h)) or 0
        else:
            if h not in there:
                del kept[k]  # you removed it from qBittorrent
                continue
            prog = float(there[h].get("progress") or 0)
        blocks.append([h, int(b), v["de"], round(prog, 3)])
    save_json("bloques_donados.json", kept)
    community("/api/c/blocks", {"instalacion": inst, "bloques": blocks})


def _to_ranges(have):
    """[True, False, True, True] -> [[0, 0], [2, 3]]"""
    out, begin = [], None
    for i, x in enumerate(list(have) + [False]):
        if x and begin is None:
            begin = i
        elif not x and begin is not None:
            out.append([begin, i - 1])
            begin = None
    return out


_MY_PIECES = {"t": 0, "datos": [], "hilo": None, "listo": False}


def my_pieces_now():
    """For the page: answer at once with what we know and bring it up to date in the background (with a big,
    busy qBittorrent asking every torrent takes minutes). The second value says if it is still updating."""
    thread = _MY_PIECES["hilo"]
    if time.time() - _MY_PIECES["t"] >= 10 and not (thread and thread.is_alive()):
        thread = _MY_PIECES["hilo"] = threading.Thread(target=_no_error, args=(my_pieces,), daemon=True)
        thread.start()
        thread.join(1)  # usually it is quick: then the page gets it fresh
    if not _MY_PIECES["listo"]:  # the first time: what has been read so far
        return _MY_PIECES.get("partial") or _engine_pieces(), True
    return _MY_PIECES["datos"], bool(thread and thread.is_alive())


def _with_sizes(out):
    for x in out.values():
        x["tiene"] = sum(b - a + 1 for a, b in x["rangos"])
        x["bytes"] = x["tiene"] * (x["pieza"] or 0)
    return sorted(out.values(), key=lambda x: -x["bytes"])


def _engine_pieces():
    out = {}
    m = _ENGINE.get("m")
    if m:
        for h, hd in list(m.handles.items()):
            try:
                if not hd.is_valid() or not hd.status().has_metadata:
                    continue
                ti = hd.torrent_file()
                have = m.have(hd)
                if any(have):
                    out[h] = {"btih": h, "nombre": m.jobs.get(h, {}).get("ruta", h).rsplit("/", 1)[-1],
                              "total": ti.num_pieces(), "pieza": ti.piece_length(), "rangos": _to_ranges(have),
                              "via": "motor", "subido": hd.status().all_time_upload, "ruta": m.jobs.get(h, {}).get("ruta", "")}
            except Exception:  # noqa: BLE001 - a strange torrent does not break the list
                continue
    return _with_sizes(out)


def my_pieces(outside=True):
    """The pieces you keep of each library torrent: those of the piece engine (single books and donated
    blocks) and those of qBittorrent (your categories). For "What I keep" and the map on the website."""
    if time.time() - _MY_PIECES["t"] < 10:
        return [x for x in _MY_PIECES["datos"] if outside or not x.get("outside")]
    out, shown = {x["btih"]: x for x in _engine_pieces()}, time.time() - 0.6
    try:
        qb = qbit_to_read()
        for t in qb_torrents(qb) if qb else ():
            h = t["hash"].lower()
            if h in out or not t.get("total_size"):
                continue
            with contextlib.suppress(Exception):
                total, piece, ranges = qb_pieces(qb, t)
                if ranges:
                    out[h] = {"btih": h, "nombre": t.get("name") or h, "total": total, "pieza": piece,
                              "rangos": ranges, "via": "qbittorrent", "subido": int(t.get("uploaded") or 0), "ruta": ""}
            if not _MY_PIECES["listo"] and time.time() - shown > 1:
                _MY_PIECES["partial"], shown = _with_sizes(out), time.time()
        for t in qb_outside(qb) if qb and outside else ():
            h = t["hash"].lower()
            with contextlib.suppress(Exception):
                total, piece, ranges = qb_pieces(qb, t)
                if ranges and h not in out:
                    out[h] = {"btih": h, "nombre": t.get("name") or h, "total": total, "pieza": piece, "rangos": ranges, "via": "qbittorrent",
                              "subido": int(t.get("uploaded") or 0), "ruta": t["_path"], "outside": True, "exact": t["_exact"]}
    except Exception:  # noqa: BLE001 - qBittorrent is off: only what the engine has
        pass
    save_qb_cache()
    data = _with_sizes(out)
    if not outside:  # what the page shows is not this
        return data
    _MY_PIECES.update(t=time.time(), datos=data, listo=True, partial=None)
    return data


_MAP = {"by_name": {}, "next": 0, "lock": threading.Lock()}


def _map_by_name():
    """{torrent name: [(collection, seeders, GB, place in the map)]} from the public map. It is one file, the same for everyone, so asking for
    it does not tell the server which torrents are yours. Without the community token, for the same reason."""
    with _MAP["lock"]:
        if time.time() >= _MAP["next"]:
            _MAP["next"] = time.time() + 300  # no answer: what we had, and another try in 5 minutes
            with contextlib.suppress(RuntimeError, LookupError, TypeError, ValueError, AttributeError):
                d, by_name = ask_server("/api/c/map", timeout=30), {}
                for group in d["grupos"]:
                    for i, cell in enumerate(d["celdas"][group[1]:group[1] + group[2]], group[1]):
                        by_name.setdefault(cell[4], []).append((group[0].rsplit("/", 1)[-1], cell[0], cell[1], i))
                _MAP.update(by_name=by_name, next=time.time() + 6 * 3600)
        return _MAP["by_name"]


def _seeders_on_map(name, path=""):
    """Today's seeders of that torrent, or None. A few names are in two collections (Libgen.li and Libgen.rs): then the
    torrent's path decides, and without one it is not known."""
    by_name, name = _map_by_name(), re.sub(r"\.torrent$", "", path.rsplit("/", 1)[-1] or name)
    found = by_name.get(name) or by_name.get(re.sub(r"^annas_archive_(data|meta)__aacid__", "", name)) or []
    if len(found) > 1 or path.startswith("external/"):
        found = [f for f in found if f"/{f[0]}/" in "/" + path]
    return found[0][1] if len(found) == 1 else None


def my_seeders():
    """{"seeders": {btih: today's seeders} of the torrents you keep, "ask": [btih]}. They are matched here, by name.
    qBittorrent gives the name inside the torrent, often another one: those are found by the path that the plan or the
    donation gave. "ask": the ones left, to be asked one by one. That tells the server that you have them, so only if
    you turned on sharing the stats, that already say it."""
    paths = _known_paths()
    found, data = {}, _MY_PIECES["datos"] if _MY_PIECES["listo"] else _engine_pieces()
    for x in data:
        found[x["btih"]] = _seeders_on_map(x["nombre"], x["ruta"] or paths.get(x["btih"]) or "")
    ask = config().get("estadisticas_anonimas", False)
    tell = ask and _tell_outside()
    sure = {x["btih"] for x in data if not x.get("outside") or tell and x["exact"]}  # the server is never asked about others
    return {"seeders": found, "ask": [h for h, n in found.items() if n is None and h in sure][:40] if ask else []}


def _known_paths():
    """{btih: path in the catalog} of the torrents of the plan and of the ones you lent space to."""
    paths = {k.split(":")[0]: v["ruta"] for k, v in _kept_blocks().items() if v.get("ruta")}
    paths.update({x["btih"].lower(): x["ruta"] for x in (read_json("plan.json", None) or {}).get("torrents") or [] if x.get("btih") and x.get("ruta")})
    return paths


# ------------------------------------------------- what you already shared in qBittorrent before Last Shelf
# Only read, never changed. Your qBittorrent can have anything, so the server is not told about it: the torrents of the
# library are recognised on this computer, and nothing about them is sent unless you say yes to the question of the page.

_OUTSIDE = {"t": 0, "ts": [], "lock": threading.Lock()}
_STOPPED = re.compile(r"paused|stopped|error|missing|meta|checking|unknown", re.I)


def qb_outside(qb):
    """The torrents of the library that qBittorrent shares outside our categories. "_exact": its id is the one of the
    catalog. If not, it has the same name and the same size as only one torrent of the public map."""
    with _OUTSIDE["lock"]:
        if time.time() - _OUTSIDE["t"] < 300:
            return _OUTSIDE["ts"]
        c, out = config(), []
        cat, m = c["categoria"] or "lastshelf", _ENGINE["m"]
        ours = {cat, cat + DONATED, cat + "-donado"}
        paths, sure = _known_paths(), read_json("outside.json", {})
        for t in json.loads(qb.get("/api/v2/torrents/info")):
            h = str(t.get("hash") or "").lower()
            if t.get("category") in ours or _STOPPED.search(t.get("state") or "") or not t.get("completed") or m and h in m.jobs:
                continue
            path = sure.get(h)
            if path is None:
                path = paths.get(h)
            if path == "":  # its name and size are the ones of another torrent
                continue
            t.update(_donado=False, _whole=True, _exact=bool(path), _path=path or "", _place=None)
            if not path:
                name = re.sub(r"\.torrent$", "", t.get("name") or "")
                same = _map_by_name().get(re.sub(r"^annas_archive_(data|meta)__aacid__", "", name)) or []
                size = int(t.get("total_size") or 0) / 1e9
                same = [f for f in same if size > 0.05 and abs(size - f[2]) < 0.006]  # the map has two decimals
                if len(same) != 1:
                    continue
                t["_place"] = same[0][3]
            out.append(t)
        _OUTSIDE.update(t=time.time(), ts=out)
        return out


def _tell_outside():
    """Can they be told and counted? Only with the stats on and if you said yes to this too."""
    return bool(config().get("estadisticas_anonimas", False) and config().get("stats_outside", False))


def outside_question():
    """How many there are, if the page has to ask you about them: only once, and only if the stats are on."""
    c = config()
    if not c.get("estadisticas_anonimas", False) or c.get("stats_outside") or c.get("stats_outside_asked"):
        return 0
    qb = qbit_to_read()
    return len(qb_outside(qb)) if qb else 0


def _confirm_outside(qb):
    """Only if you said yes. The map says which torrent is in each place: with it, the id of yours is compared here.
    The server is asked for a place of its own map, never for an id of your qBittorrent."""
    if not qb or not _tell_outside():
        return
    sure, new = read_json("outside.json", {}), 0
    for t in qb_outside(qb):
        if t["_exact"] or new >= 40:
            continue
        r = ask_server(f"/api/c/map/{t['_place']}", timeout=30)
        name = str(r.get("ruta") or "").rsplit("/", 1)[-1]
        if re.sub(r"\.torrent$|^annas_archive_(data|meta)__aacid__", "", name) != re.sub(r"\.torrent$|^annas_archive_(data|meta)__aacid__", "", t["name"]):
            _MAP["next"] = 0  # the map has changed since: with the new one, the next time
            break
        sure[t["hash"].lower()] = r["ruta"] if str(r.get("btih")).lower() == t["hash"].lower() else ""
        new += 1
        time.sleep(0.2)
    if new:
        save_json("outside.json", sure)
        _OUTSIDE["t"] = 0


def _outside_to_count(qb):
    """The ones that count in what you share: if you said yes, and only the ones whose id is the one of the catalog."""
    if not qb or not _tell_outside():
        return []
    return [t for t in qb_outside(qb) if t["_exact"]]


def _report_pieces(inst):
    """Sends the map of the website which pieces you keep (anonymous; with your nickname only if you turned it on)."""
    data = [x for x in my_pieces(outside=_tell_outside()) if not x.get("outside") or x["exact"]]
    community("/api/c/pieces", {"instalacion": inst, "mostrar_apodo": bool(config().get("apodo_en_mapa")),
                                "torrents": [[x["btih"], x["total"], x["rangos"]] for x in data]})


def _finish_blocks(qb=None):
    """Blocks donated through qBittorrent (without the piece engine) that already have metadata: marks the files that fall
    in their stretch and starts them. If those files are giant (more than twice the block), it does not download them: it
    would be much more than what you lent. Returns how many are still waiting."""
    pending = read_json("donaciones_pendientes.json", {})
    if not pending:
        return 0
    qb = qb or qbit()
    for h, val in list(pending.items()):
        info = qb.info(h)
        if not info:  # you removed it from qBittorrent
            del pending[h]
            continue
        files = qb.files(h)
        if not files:
            continue  # no metadata yet
        begin, end, size = val if isinstance(val, list) and len(val) == 3 else (0, None, 0)
        want, pos = [], 0
        for i, f in enumerate(files):
            a, b = pos, pos + int(f.get("size") or 0)
            pos = b
            if b > begin and (end is None or a < end):
                want.append((i, b - a))
        if size and sum(x[1] for x in want) > 2 * size:
            qb.post("/api/v2/torrents/delete", {"hashes": h, "deleteFiles": "false"})  # nothing was downloaded yet, and what is there was there before
            kept = _kept_blocks()
            for k in [k for k in kept if k.startswith(h + ":")]:
                del kept[k]
            save_json("bloques_donados.json", kept)
            _log_engine(f"Bloque de {info.get('name')}: sus archivos son gigantes y sin el motor de piezas "
                      f"tendría que bajar mucho más de lo que prestaste. Lo salté.")
        else:
            ids = {i for i, _ in want}
            every = list(range(len(files)))
            try:
                qb.priority(h, [i for i in every if i not in ids], 0)
                qb.priority(h, [i for i in every if i in ids], 1)
                qb.start(h)
            except urllib.error.HTTPError:  # without choosing, it would download all of it: stopped, and we try again later
                qb.stop(h)
                continue
        del pending[h]
    save_json("donaciones_pendientes.json", pending)
    return len(pending)


def task_inventory(t, folder):
    if not os.path.isdir(folder):
        raise RuntimeError(f"No existe la carpeta {folder}")
    on_disk = {}
    for root, _, names in os.walk(folder):
        for n in names:
            k = core.key_of(n)
            if k:
                on_disk.setdefault(k, []).append(os.path.join(root, n))
    t.write(f"{sum(len(v) for v in on_disk.values()):,} archivos reconocibles. Consultando el catálogo...")
    keys = list(on_disk)
    info = {}
    for i in range(0, len(keys), 20000):
        info.update(ask_server("/api/identify", {"claves": keys[i:i + 20000]}, timeout=600))
        t.write(f"  {min(i + 20000, len(keys)):,} de {len(keys):,}")
    rows, by = [], {}
    for k, ps in on_disk.items():
        d = info.get(k) or {}
        for p in ps:
            size = os.path.getsize(p)
            kind = d.get("tipo_nombre") or "(sin metadatos)"
            rows.append([d.get("titulo", ""), d.get("autor", ""), d.get("anio", ""), d.get("idiomas", ""),
                          d.get("extension", ""), kind, size, d.get("md5", k), p])
            e = by.setdefault(kind, [0, 0]); e[0] += 1; e[1] += size
    target = data_path("inventario.csv")
    os.makedirs(DATA, exist_ok=True)
    with open(target, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["titulo", "autor", "anio", "idiomas", "formato", "tipo", "tamano", "md5", "ruta"])
        w.writerows(rows)
    t.data = {"csv": target, "por_tipo": sorted(([k, n, b] for k, (n, b) in by.items()), key=lambda x: -x[2]),
               "total": len(rows)}
    t.write(f"Inventario guardado en {target}")


# ----------------------------------------------------------------------------- portadas

COVER_HOSTS = ("libgen.li", "libgen.rs", "libgen.is", "archive.org", "openlibrary.org", "od-cdn.com", "amazon.com",
               "media-amazon.com", "googleusercontent.com")


def _cover_url(url):
    """Is it an address of one of those sites? The name has to end there: amazon.com.example.net is not Amazon."""
    try:
        p = urllib.parse.urlparse(url)
        host = (p.hostname or "").lower().rstrip(".")
        return p.scheme in ("http", "https") and p.port in (None, 80, 443) and any(host == h or host.endswith("." + h) for h in COVER_HOSTS)
    except ValueError:
        return False


class _CoverRedirect(urllib.request.HTTPRedirectHandler):
    """A site can send us to another address: it has to be one of those sites too, never your own network."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _cover_url(newurl):
            raise urllib.error.URLError("the cover is somewhere else")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_COVER_OPENER = urllib.request.build_opener(_Https(), _CoverRedirect)


def get_cover(url):
    """Downloads the cover from here (without the browser's headers, which some sites block) and keeps it in data/covers.
    Returns (bytes, type) or None."""
    import hashlib
    if not _cover_url(url):
        return None
    folder = os.path.join(DATA, FILES["portadas"])
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, hashlib.sha1(url.encode()).hexdigest())
    if os.path.exists(path):
        with open(path, "rb") as fh:
            data = fh.read()
    else:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "image/*"})
            with _COVER_OPENER.open(req, timeout=12) as r:
                data = r.read(3_000_000) if (r.headers.get("Content-Type") or "").startswith("image/") else b""
        except (urllib.error.URLError, OSError, ValueError):
            return None  # a passing failure: it is not kept, another day it is tried again
        with open(path, "wb") as fh:
            fh.write(data)  # empty = "there is no cover", so as not to ask again
    if not data:
        return None
    kind = ("image/png" if data[:4] == b"\x89PNG" else "image/gif" if data[:3] == b"GIF"
            else "image/webp" if data[8:12] == b"WEBP" else "image/jpeg")
    return data, kind


class Covers:
    """The last covers taken out of your books. Only some MB of them: keeping them all took 1 GB for every 500
    comics with a cover of 2 MB."""
    def __init__(self, limit=64 * 1024 ** 2):
        self.limit, self.bytes, self.kept, self.lock = limit, 0, {}, threading.Lock()

    @staticmethod
    def _size(r):
        return 500 + (len(r[0]) if r else 0)  # "it has no cover" takes something too: its path

    def get(self, key):
        """(is it here?, the cover)"""
        with self.lock:
            if key not in self.kept:
                return False, None
            r = self.kept[key] = self.kept.pop(key)  # the last one used goes to the end
            return True, r

    def put(self, key, r):
        with self.lock:
            if key in self.kept:
                self.bytes -= self._size(self.kept.pop(key))
            self.kept[key] = r
            self.bytes += self._size(r)
            while self.bytes > self.limit:
                self.bytes -= self._size(self.kept.pop(next(iter(self.kept))))


_COVERS = Covers()


def _image_type(d):
    return ("image/png" if d[:4] == b"\x89PNG" else "image/gif" if d[:3] == b"GIF"
            else "image/webp" if d[8:12] == b"WEBP" else "image/jpeg" if d[:2] == b"\xff\xd8" else None)


def cover_in_file(path):
    """The cover that the book itself has (EPUB, CBZ, FB2, MOBI/AZW). It does not depend on any website. Returns
    (bytes, type) or None."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (path, st.st_size, st.st_mtime)
    known, r = _COVERS.get(key)
    if known:
        return r
    data = None
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
        if head[:4] == b"PK\x03\x04":
            with zipfile.ZipFile(path) as z:
                names = z.namelist()
                imgs = [n for n in names if n.lower().rsplit(".", 1)[-1] in ("jpg", "jpeg", "png", "gif", "webp")]
                chosen = None
                if "META-INF/container.xml" in names:  # EPUB: the one that the OPF marks as the cover
                    cont = reader.zip_start(z, "META-INF/container.xml", 100_000).decode("utf-8", "replace")
                    opf = re.search(r'full-path="([^"]+)"', cont).group(1)
                    x = reader.zip_start(z, opf, 300_000).decode("utf-8", "replace")
                    base = opf.rsplit("/", 1)[0] + "/" if "/" in opf else ""
                    items = {m.group(0): m for m in re.finditer(r"<(?:\w+:)?item\b[^>]*>", x)}
                    def attr(tag, k):
                        m = re.search(k + r'\s*=\s*"([^"]*)"', tag)
                        return m.group(1) if m else ""
                    m = re.search(r'<meta[^>]*name="cover"[^>]*content="([^"]+)"', x) or \
                        re.search(r'<meta[^>]*content="([^"]+)"[^>]*name="cover"', x)
                    for tag in items:
                        if (m and attr(tag, "id") == m.group(1)) or "cover-image" in attr(tag, "properties"):
                            href = urllib.parse.unquote(attr(tag, "href"))
                            cand = os.path.normpath(base + href).replace("\\", "/")
                            if cand in names and cand in imgs:
                                chosen = cand
                                break
                    if not chosen:
                        with_cover = [n for n in imgs if "cover" in n.lower() or "portada" in n.lower()]
                        chosen = with_cover[0] if with_cover else None
                if not chosen and imgs:  # CBZ (or an EPUB without the mark): the first image
                    chosen = sorted(imgs)[0] if "META-INF/container.xml" not in names else max(
                        imgs, key=lambda n: z.getinfo(n).file_size)
                if chosen and z.getinfo(chosen).file_size < 5_000_000:
                    data = z.read(chosen)
        elif b"<FictionBook" in head or path.lower().endswith(".fb2"):
            with open(path, "rb") as fh:
                x = fh.read(8_000_000).decode("utf-8", "replace")
            m = re.search(r'<coverpage>.*?href="#([^"]+)"', x, re.S)
            if m:
                b = re.search(r'<binary[^>]*id="' + re.escape(m.group(1)) + r'"[^>]*>(.*?)</binary>', x, re.S)
                if b:
                    import base64
                    data = base64.b64decode(re.sub(r"\s+", "", b.group(1)))
        elif head[60:68] == b"BOOKMOBI":  # MOBI / AZW: the image record that EXTH 201 points to
            with open(path, "rb") as fh:
                whole = fh.read(40_000_000)
            n = int.from_bytes(whole[76:78], "big")
            offs = [int.from_bytes(whole[78 + 8 * i:82 + 8 * i], "big") for i in range(n)] + [len(whole)]
            r0 = whole[offs[0]:offs[1]]
            mobi = r0[16:]
            first = int.from_bytes(mobi[92:96], "big")
            exth = mobi[int.from_bytes(mobi[4:8], "big"):]
            cover = None
            if exth[:4] == b"EXTH":
                i = 12
                for _ in range(min(int.from_bytes(exth[8:12], "big"), 300)):
                    kind, size = int.from_bytes(exth[i:i + 4], "big"), int.from_bytes(exth[i + 4:i + 8], "big")
                    if size < 8:
                        break
                    if kind == 201:
                        cover = int.from_bytes(exth[i + 8:i + size], "big")
                    i += size
            if cover is not None and 0 < first + cover < n:
                k = first + cover
                data = whole[offs[k]:offs[k + 1]]
    except Exception:  # noqa: BLE001 - a strange or half-done book: no cover
        data = None
    r = (data, _image_type(data)) if data and _image_type(data) else None
    _COVERS.put(key, r)
    return r


def server_cover(md5):
    """The cover that the catalog server keeps. It is copied to data/covers so as not to ask for it again. Returns
    (bytes, type) or None."""
    md5 = md5.lower()
    if not re.fullmatch(r"[0-9a-f]{32}", md5):
        return None
    folder = data_path("portadas")
    local_path = os.path.join(folder, "md5_" + md5)
    if os.path.exists(local_path):
        # every 2 weeks it is asked for again: the server may have a better one
        if os.path.getsize(local_path) and time.time() - os.path.getmtime(local_path) < 14 * 86400:
            with open(local_path, "rb") as fh:
                return fh.read(), "image/jpeg"
        if time.time() - os.path.getmtime(local_path) < 7 * 86400:
            return None  # the server did not have it a while ago
    urls = [u.rstrip("/") for u in config()["servidor"].split() if u.strip()]
    if _GOOD["url"] in urls:
        urls.remove(_GOOD["url"]); urls.insert(0, _GOOD["url"])
    head = {"User-Agent": "LastShelf/2"}
    if config().get("servidor_clave"):
        head["Authorization"] = "Bearer " + config()["servidor_clave"]
    for base in urls[:2]:
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{base}/api/portada/{md5}", headers=head), timeout=30) as r:
                data = r.read(2_000_000)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                data = b""
            else:
                continue
        except (urllib.error.URLError, OSError):
            continue
        os.makedirs(folder, exist_ok=True)
        with open(local_path, "wb") as fh:
            fh.write(data)
        return (data, "image/jpeg") if data else None
    return None


# ----------------------------------------------------------------------------- nombres legibles

_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def _clean(t, maximum=150):
    t = _FORBIDDEN.sub(" ", t or "")
    t = re.sub(r"\s+", " ", t).strip(" .")
    # letters for Windows, bytes for the disks of a NAS or Linux: 255 at most, and a Chinese letter takes 3
    short = t[:maximum].encode("utf-8", "ignore")[:200].decode("utf-8", "ignore")
    if len(short) < len(t):
        word = short.rsplit(" ", 1)[0]
        t = (word if len(word) > len(short) // 2 else short).strip(" .")
    return "" if t.lower() in _RESERVED else t


def readable_name(book, ext):
    """The original name if it can be read (it has words); if not, "Author - Title (year)"."""
    orig = re.split(r"[\\/]", (book or {}).get("nombre_original") or "")[-1]
    stem = orig.rsplit(".", 1)[0] if "." in orig else orig
    if re.search(r"[^\W\d_]{3,}.*[\s_\-]+.*[^\W\d_]{2,}", stem) and not core.MD5_RE.fullmatch(stem.lower()):
        base = _clean(stem)
    else:
        l = book or {}
        author = (l.get("autor") or "").split(";")[0].strip()
        title = (l.get("titulo") or "").strip()
        if author and core.norm(title).startswith(core.norm(author)):  # the title already has the author
            author = ""
        base = _clean(" - ".join(x for x in (author, title) if x) + (f" ({l['anio']})" if l.get("anio") else ""))
    return f"{base}.{core.file_ext(ext)}" if base else None


def rename_engine_files(write=print):
    """Readable names for the loose files that our own engine downloaded (it keeps sharing them)."""
    m = _ENGINE["m"]
    if m is None or not m.has_loose():
        return 0
    with _RENAMING["lock"]:
        xs = m.files()
        if not any(x["clave"] and core.key_of(os.path.basename(x["ruta"])) == x["clave"] and x["progreso"] >= 1 for x in xs):
            return 0  # all of them have their name
        records = {x["id"]: x["libro"] for x in my_books()[0] if x["origen"] == "motor"}
        used, done, skipped, change = {x["ruta"].lower() for x in xs}, 0, 0, []
        for x in xs:
            if x["progreso"] < 1:
                continue
            file, k = os.path.basename(x["ruta"]), x["clave"]
            book = records.get(_path_id(x["ruta"]))
            ext = file.rsplit(".", 1)[-1] if "." in file else ((book or {}).get("extension") or "bin")
            new = readable_name(book, ext.lower()) if k and book and core.key_of(file) == k else None
            if not new:
                skipped += 1
                continue
            folder = os.path.dirname(x["ruta"])
            target = os.path.join(folder, new)
            if target.lower() in used or os.path.exists(target):  # two books with the same name
                new = new.rsplit(".", 1)[0] + f" [{k[-6:]}]." + new.rsplit(".", 1)[1]
                target = os.path.join(folder, new)
                if target.lower() in used or os.path.lexists(target):
                    skipped += 1
                    continue
            inside = x["nombre"].rsplit("/", 1)[0] + "/" if "/" in x["nombre"] else ""
            change.append((file, (x["btih"], x["indice"], inside + new)))
            used.add(target.lower())
        for (file, _), r in zip(change, m.rename_many([x[1] for x in change])):
            if isinstance(r, OSError):
                write(f"  no pude renombrar {file}: error {r.errno}")
            done += r is True
        if done:
            write(f"Nombres legibles: {done} renombrados, {skipped} sin cambio.")
        return done


def rename_all(write=print):
    """The button that gives readable names: what our own engine has and what qBittorrent has, depending on what you use."""
    done = rename_engine_files(write)
    if method() == "qbittorrent" or qbit_to_read():
        return done + rename_qbit_files(write)
    if not done:
        write("Nombres legibles: 0 renombrados, 0 sin cambio.")
    return done


def _next_to(x, name):
    """Is there already a file with that name next to this book of qBittorrent? Renaming could write over it."""
    return bool(x.get("ruta")) and os.path.lexists(os.path.join(os.path.dirname(x["ruta"]), name.rsplit("/", 1)[-1]))


def rename_qbit_files(write=print):
    """Gives readable names to the chosen files, through qBittorrent (it keeps sharing them)."""
    books = [x for x in my_books()[0] if x["origen"] == "qbittorrent"]
    qb = qbit()
    names = read_json("nombres.json", {})
    used, done, skipped, no_torrent = set(), 0, 0, set()
    for x in books:
        used.add(x["nombre_torrent"].lower())
    for x in books:
        k = x["clave"]
        if not k or not x["libro"] or core.key_of(x["archivo"]) != k:
            skipped += 1  # no data, or it already has a readable name
            continue
        ext = x["archivo"].rsplit(".", 1)[-1] if "." in x["archivo"] else (x["libro"].get("extension") or "bin")
        new = readable_name(x["libro"], ext.lower())
        if not new:
            skipped += 1
            continue
        folder = x["nombre_torrent"].rsplit("/", 1)[0] + "/" if "/" in x["nombre_torrent"] else ""
        target = folder + new
        if target.lower() in used or _next_to(x, target):  # two books with the same name
            target = folder + new.rsplit(".", 1)[0] + f" [{k[-6:]}]." + new.rsplit(".", 1)[1]
            if target.lower() in used or _next_to(x, target):
                skipped += 1
                continue
        try:
            qb.post("/api/v2/torrents/renameFile", {"hash": x["hash"], "oldPath": x["nombre_torrent"], "newPath": target})
            forget_qb_files(x["hash"])
        except urllib.error.HTTPError as e:
            if e.code == 404:  # qBittorrent no longer has that torrent (you removed it): nothing to rename
                no_torrent.add(x["hash"])
            else:
                write(f"  no pude renombrar {x['archivo']}: error {e.code}")
            continue
        names[f"{x['hash']}:{x['indice']}"] = k
        used.add(target.lower())
        done += 1
    save_json("nombres.json", names)
    write(f"Nombres legibles: {done} renombrados, {skipped} sin cambio."
             + (f" {len(no_torrent)} torrent(s) ya no están en qBittorrent: se saltaron." if no_torrent else ""))
    return done


# ----------------------------------------------------------------------------- mis libros

_MY = {"rutas": set(), "meta": {}, "sin_ficha": {}, "servidor": None, "whole": []}


def _load_records():
    """The catalog's data about your books, kept on disk so as not to ask for it every time the app opens (with the whole
    catalog, each book takes several reads on the server's disk)."""
    server = config().get("servidor")
    if _MY["servidor"] == server:
        return
    try:  # 200,000 books take about 150 MB: more than this comes from before, when each donated file was asked for
        big = os.path.getsize(data_path("fichas.json")) > 400 * 1024 ** 2
    except OSError:
        big = False
    d = {} if big else read_json("fichas.json", {})  # reading it would take several GB, and it can be asked for again
    if d.get("servidor") == server:
        _MY["meta"], _MY["sin_ficha"] = d.get("fichas", {}), d.get("sin_ficha", {})
    else:  # another catalog: start again
        _MY["meta"], _MY["sin_ficha"] = {}, {}
    _MY["servidor"] = server


def _save_records():
    save_json("fichas.json", {"servidor": _MY["servidor"], "fichas": _MY["meta"], "sin_ficha": _MY["sin_ficha"]}, small=True)


def _path_id(path):
    import hashlib
    return hashlib.sha1(path.encode("utf-8", "surrogatepass")).hexdigest()[:16]


# ------------------------------------------------------------- qBittorrent answers we can remember
# A big library has hundreds of torrents with tens of thousands of files each, and a busy qBittorrent can take
# seconds per answer. A torrent's file list and pieces only change when its downloaded bytes, its size (what is
# chosen) or its folder change, so we remember them by those and ask again only for the torrents that changed.
# Of the torrents you share whole we never keep the list of files, that can have millions: only how many there are.
_QB_CACHE = {"books": None, "pieces": None, "whole": None, "dirty": False, "lock": threading.RLock()}
_FILE_KEYS = ("index", "name", "size", "progress", "priority", "piece_range")
WHOLE_AGE = 300  # a whole torrent that is still downloading changes all the time: it is counted again every 5 minutes


def _qb_key(t):
    return [int(t.get("completed") or 0), int(t.get("size") or 0), t.get("save_path") or ""]


def _qb_cache(kind):
    with _QB_CACHE["lock"]:
        if _QB_CACHE[kind] is None:
            _QB_CACHE[kind] = read_json(f"qbit_{kind}.json", {}) if config().get("qbit_url") else {}
            with contextlib.suppress(OSError):  # from before: also with the files of the whole ones, it could take GBs
                os.remove(data_path("qbit_files.json"))
        return _QB_CACHE[kind]


def save_qb_cache():
    with _QB_CACHE["lock"]:
        if not _QB_CACHE["dirty"]:
            return
        _QB_CACHE["dirty"] = False
        ready = {kind: dict(_QB_CACHE[kind]) for kind in ("books", "pieces", "whole") if _QB_CACHE[kind] is not None}
    for kind, data in ready.items():
        save_json(f"qbit_{kind}.json", data, small=True)


def qb_torrents(qb, only=None):
    """The torrents that Last Shelf handles in qBittorrent. "_donado" (donated): the ones in the category of donated
    ones. "_whole": the ones you share whole, donated or adopted."""
    cat, adopted, out = config()["categoria"] or "lastshelf", read_json("adopted.json", {}), []
    for suf in ("", DONATED, "-donado"):  # "-donado": versions before 1.2.3
        for t in json.loads(qb.get(f"/api/v2/torrents/info?category={urllib.parse.quote(cat + suf)}")):
            t["_donado"], t["_whole"] = bool(suf), bool(suf) or t["hash"].lower() in adopted
            out.append(t)
    return out


def _ask_files(qb, h):
    """The files of a qBittorrent torrent that matter to us: the chosen ones and the complete ones."""
    return [{k: f[k] for k in _FILE_KEYS if k in f} for f in json.loads(qb.get(f"/api/v2/torrents/files?hash={h}"))
            if f.get("priority", 0) > 0 or f.get("progress", 0) >= 1]


def qb_files(qb, t):
    """The files of a torrent with books of yours. Not for the ones you share whole: see qb_whole()."""
    cache, h, key = _qb_cache("books"), t["hash"].lower(), _qb_key(t)
    hit = cache.get(h)
    if hit and hit[0] == key:
        return hit[1]
    fs = _ask_files(qb, h)
    with _QB_CACHE["lock"]:
        cache[h] = [key, fs]
        _QB_CACHE["dirty"] = True
    return fs


def _is_complete(t):
    return float(t.get("progress") or 0) >= 1 and int(t.get("size") or 0) >= int(t.get("total_size") or 0) > 0


def qb_whole(qb, t, ask=True):
    """What we need to know of a torrent you share whole, counted once: {"files" (chosen), "ready" (complete ones),
    "books" (ready, and with the id of a book in their name), "ranges" (pieces of the ready ones), "yours" (the files you
    had chosen before adopting it)}. With ask=False, what is known: None if it was never counted."""
    cache, h = _qb_cache("whole"), t["hash"].lower()
    key, hit = [int(t.get("completed") or 0), int(t.get("size") or 0)], cache.get(h)
    if hit and (not ask or hit["key"] == key or not _is_complete(t) and 0 <= time.time() - hit["t"] < WHOLE_AGE):
        return hit
    if not ask:
        return None
    yours = set(read_json("adopted.json", {}).get(h) or ())
    fs = _ask_files(qb, h)
    chosen = [f for f in fs if f.get("priority", 0) > 0]
    ready = [f for f in chosen if f.get("progress", 0) >= 1]
    hit = {"key": key, "t": int(time.time()), "files": len(chosen), "ready": len(ready),
           "books": sum(1 for f in ready if f.get("index") not in yours and core.key_of(f["name"])),
           "ranges": [] if _is_complete(t) else _ranges_of(fs), "yours": [f for f in chosen if f.get("index") in yours]}
    with _QB_CACHE["lock"]:
        cache[h] = hit
        _QB_CACHE["dirty"] = True
    return hit


def _ranges_of(fs):
    """The pieces of the complete files, joined: [[first, last], ...]"""
    ranges = []
    for a, b in sorted(tuple(f["piece_range"]) for f in fs if f.get("progress", 0) >= 1 and len(f.get("piece_range") or ()) == 2):
        if ranges and a <= ranges[-1][1] + 1:
            ranges[-1][1] = max(ranges[-1][1], b)
        else:
            ranges.append([a, b])
    return ranges


def qb_pieces(qb, t):
    """(pieces in the torrent, piece size, ranges of pieces we have) of a qBittorrent torrent. A complete file
    means all its pieces are here, so the ranges come from the file list we already keep: asking qBittorrent
    for the state of every piece takes seconds per torrent when it is busy. The piece size never changes."""
    cache, h = _qb_cache("pieces"), t["hash"].lower()
    size = cache.get(h)
    if not isinstance(size, int):
        size = int(json.loads(qb.get(f"/api/v2/torrents/properties?hash={h}")).get("piece_size") or 0)
        if not size:
            return 0, 0, []
        with _QB_CACHE["lock"]:
            cache[h] = size
            _QB_CACHE["dirty"] = True
    total = -(-int(t.get("total_size") or 0) // size)
    if t.get("_whole"):
        return total, size, [[0, total - 1]] if _is_complete(t) else qb_whole(qb, t)["ranges"]
    return total, size, _ranges_of(qb_files(qb, t))


def forget_qb_files(h):
    with _QB_CACHE["lock"]:
        for kind in ("books", "whole"):
            if _qb_cache(kind).pop(h.lower(), None) is not None:
                _QB_CACHE["dirty"] = True


def _from_qbittorrent(warnings, whole=None, ask=True):
    """Chosen files (priority > 0) of the torrents in our category. The ones you share whole go to the list "whole", one
    entry each: their files are only read to count them once (and not even that with ask=False)."""
    try:
        c = config()
        qb = qbit_to_read()
        if qb is None:
            return []
        ts = qb_torrents(qb)
    except RuntimeError as e:
        warnings.append(str(e))
        return []
    if ts:
        mark_qbit_used()
    books, names = [], read_json("nombres.json", {})
    extras = set(read_json("extras_qbit.json", []))
    dont_want = {k.lower() for k in read_json("listas.json", {}).get("no_quiero", {})}
    take_extras = bool(c.get("extras", True))
    stat = library.stat_by_folder()
    for t in ts:
        try:
            if t["_whole"]:
                n = None
                with contextlib.suppress(Exception):  # it did not answer now: it is counted the next time
                    n = qb_whole(qb, t, ask)
                if whole is not None:
                    whole.append(_whole_torrent(t, n))
                fs = (n or {}).get("yours") or []
            else:
                fs = qb_files(qb, t)
        except Exception:  # noqa: BLE001 - one torrent that does not answer does not empty the list
            continue
        if take_extras and not t["_whole"]:
            # Books that you did NOT choose but that are complete because they came in the same pieces: qBittorrent keeps
            # them hidden in its .parts file. Marking them takes them out to the disk without downloading one more byte.
            # They are shown as "Extras".
            added = [f for f in fs if f.get("priority", 0) == 0 and f.get("progress", 0) >= 1
                      and (core.key_of(f["name"]) or "").lower() not in dont_want]
            if added:
                with contextlib.suppress(Exception):
                    qb.priority(t["hash"], [f["index"] for f in added], 1)
                    for f in added:
                        f["priority"] = 1
                        extras.add(f"{t['hash']}:{f['index']}")
                    save_json("extras_qbit.json", sorted(extras))
        for f in fs:
            if f.get("priority", 0) <= 0:
                continue
            path = os.path.normpath(os.path.join(t["save_path"], f["name"]))
            st = stat(path)
            books.append({"_st": st, "clave": names.get(f"{t['hash']}:{f.get('index')}") or core.key_of(f["name"]),
                           "archivo": os.path.basename(f["name"]), "ruta": path,
                           "origen": "qbittorrent",
                           "hash": t["hash"], "indice": f.get("index"), "nombre_torrent": f["name"],
                           "tamano": f["size"], "progreso": f["progress"], "existe": st is not None,
                           "torrent": t["name"], "estado": t["state"], "subido": t.get("uploaded", 0),
                           "extra": f"{t['hash']}:{f.get('index')}" in extras})
    save_qb_cache()
    return books


def _whole_torrent(t, n):
    """A torrent of qBittorrent that you share whole, as one entry. "_root" is where it is on the disk."""
    root, base = os.path.normpath(t.get("content_path") or "."), os.path.normpath(t.get("save_path") or ".")
    return {"hash": t["hash"].lower(), "name": t.get("name") or t["hash"], "via": "qbittorrent", "donated": t["_donado"],
            "size": int(t.get("size") or 0), "progress": float(t.get("progress") or 0), "state": t.get("state") or "",
            "down": int(t.get("dlspeed") or 0), "up": int(t.get("upspeed") or 0), "given": int(t.get("uploaded") or 0),
            "files": n and n["files"], "ready": n and n["ready"], "_books": (n or {}).get("books") or 0,
            "_base": base, "_root": "" if root in (".", base) else root}


def _whole_paths(whole, folders):
    """(folders of the whole torrents, loose files of theirs) that are not books of the folders you added. A torrent
    without a folder of its own leaves its files next to others: only then, and only if you added that folder, they are
    looked at one by one."""
    skip, files = [x["_root"] for x in whole if x["_root"]], set()
    for x in whole:
        if not x["_root"] and any(library.contains(f, x["_base"]) or library.contains(x["_base"], f) for f in folders):
            with contextlib.suppress(Exception):
                files.update(os.path.normpath(os.path.join(x["_base"], f[1])) for f in _open_whole(x["hash"], x["via"]))
    return skip, files


# ----------------------------------------------------------------------------- metadata of the file itself

_FILE_META = {"datos": None, "cambios": 0, "t": 0}


def _clean_meta(t):
    t = re.sub(r"\s+", " ", html.unescape(str(t or ""))).strip(" \x00")
    return t[:300]


def _file_key(path, st=None):
    """path|size|date: if the file changes, the key changes. None if it is not there."""
    if st is None:
        try:
            x = os.stat(path)
        except OSError:
            return None
        st = (x.st_size, x.st_mtime)
    return f"{path}|{st[0]}|{int(st[1])}"


def file_meta(path, st=None, cache_only=False):
    """Title and author read FROM THE FILE (EPUB, MOBI/AZW/PRC, FB2, PDF), for books that the catalog does not know. It
    only reads headers: fast, and nothing is run. Returns {} if it cannot be done.
    With cache_only=True it opens nothing: None if it has not been read yet."""
    if _FILE_META["datos"] is None:
        _FILE_META["datos"] = read_json("metas_archivo.json", {})
    key = _file_key(path, st)
    if key is None:
        return {}
    if key in _FILE_META["datos"]:
        return _FILE_META["datos"][key]
    if cache_only:
        return None
    title = author = ""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
        if head[:4] == b"PK\x03\x04":  # EPUB
            with zipfile.ZipFile(path) as z:
                cont = reader.zip_start(z, "META-INF/container.xml", 100_000).decode("utf-8", "replace")
                opf = re.search(r'full-path="([^"]+)"', cont).group(1)
                x = reader.zip_start(z, opf, 200_000).decode("utf-8", "replace")
                m = re.search(r"<dc:title[^>]*>(.*?)</dc:title>", x, re.S | re.I)
                title = m.group(1) if m else ""
                author = "; ".join(re.findall(r"<dc:creator[^>]*>(.*?)</dc:creator>", x, re.S | re.I)[:3])
        elif head[60:68] in (b"BOOKMOBI", b"TEXtREAd"):  # MOBI / AZW / PRC
            with open(path, "rb") as fh:
                data = fh.read(400_000)
            title = data[:32].split(b"\x00")[0].decode("latin-1").replace("_", " ")
            r0 = int.from_bytes(data[78:82], "big")
            mobi = data[r0 + 16:]
            if mobi[:4] == b"MOBI":
                cod = "utf-8" if int.from_bytes(mobi[12:16], "big") == 65001 else "cp1252"
                off, length = int.from_bytes(mobi[68:72], "big"), int.from_bytes(mobi[72:76], "big")
                if 0 < length < 2000:
                    title = data[r0 + off:r0 + off + length].decode(cod, "replace")
                hl = int.from_bytes(mobi[4:8], "big")
                exth = mobi[hl:]
                if exth[:4] == b"EXTH":
                    n, i, authors = int.from_bytes(exth[8:12], "big"), 12, []
                    for _ in range(min(n, 200)):
                        kind, size = int.from_bytes(exth[i:i + 4], "big"), int.from_bytes(exth[i + 4:i + 8], "big")
                        if size < 8:
                            break
                        v = exth[i + 8:i + size].decode(cod, "replace")
                        if kind == 100:
                            authors.append(v)
                        elif kind == 503:
                            title = v
                        i += size
                    author = "; ".join(authors[:3])
        elif b"<FictionBook" in head or path.lower().endswith(".fb2"):
            with open(path, "rb") as fh:
                x = fh.read(200_000).decode("utf-8", "replace")
            m = re.search(r"<book-title>(.*?)</book-title>", x, re.S)
            title = m.group(1) if m else ""
            a = re.search(r"<author>(.*?)</author>", x, re.S)
            if a:
                author = " ".join(re.findall(r"<(?:first|middle|last)-name>(.*?)</", a.group(1)))
        elif head[:5] == b"%PDF-":
            with open(path, "rb") as fh:
                x = fh.read(1_000_000)
                if len(x) == 1_000_000:
                    fh.seek(max(0, os.path.getsize(path) - 1_000_000))
                    x += fh.read()
            def pdfstr(k):
                m = re.search(rb"/" + k + rb"\s*\((.*?)(?<!\\)\)", x, re.S)
                if not m:
                    return ""
                b = m.group(1)
                if b[:2] == b"\xfe\xff":
                    return b[2:].decode("utf-16-be", "replace")
                return b.decode("latin-1").replace("\\(", "(").replace("\\)", ")")
            title, author = pdfstr(b"Title"), pdfstr(b"Author")
    except Exception:  # noqa: BLE001 - a strange or half-done file: no metadata
        pass
    title, author = _clean_meta(re.sub(r"<[^>]+>", "", title)), _clean_meta(re.sub(r"<[^>]+>", "", author))
    if re.fullmatch(r"(?i)(untitled|unknown|sin t[ií]tulo|microsoft word.*|[0-9a-f]{32})?", title):
        title = ""
    r = {"titulo": title, "autor": author, "del_archivo": True} if title else {}
    _FILE_META["datos"][key] = r
    _FILE_META["cambios"] += 1
    _save_every(_FILE_META, "metas_archivo.json")
    return r


def _save_every(cache, file, seconds=30):
    """Saves a cache that keeps growing, but not at every change (with thousands of books it would be very slow)."""
    if cache["cambios"] and time.time() - cache["t"] > seconds:
        save_json(file, dict(cache["datos"]), small=True)  # a copy: another task may be adding to it
        cache["cambios"], cache["t"] = 0, time.time()


_MD5S = {"datos": None, "cambios": 0, "t": 0}
_READING = threading.Lock()  # My books and "See what can be shared" need the same files: each one is read once


def file_md5(path, st=None, cache_only=False):
    """md5 of the content (kept in data/md5s.json by path+size+date).
    With cache_only=True it does not read the file: "" if it has not been worked out yet."""
    import hashlib
    if _MD5S["datos"] is None:
        _MD5S["datos"] = read_json("md5s.json", {})
    key = _file_key(path, st)
    if key is None:
        return None
    if key in _MD5S["datos"]:
        return _MD5S["datos"][key]
    if int(key.rsplit("|", 2)[1]) > 2 * 1024 ** 3:
        return None
    if cache_only:
        return ""
    with _READING:
        if key in _MD5S["datos"]:  # the other task has just read it
            return _MD5S["datos"][key]
        h = hashlib.md5()
        try:
            with open(path, "rb") as fh:
                for block in iter(lambda: fh.read(1 << 20), b""):
                    h.update(block)
        except OSError:
            return None
        _MD5S["datos"][key] = h.hexdigest()
        _MD5S["cambios"] += 1
        _save_every(_MD5S, "md5s.json")
        return h.hexdigest()


_FULL_CHECK = threading.Lock()  # the full check, one at a time


def my_books():
    """Everything you have: what is in qBittorrent, in the piece engine and in your folders."""
    with _FULL_CHECK:
        return _my_books()[:2]


def _my_books(quick=False):
    """(books, warnings, pending). With quick=True it does not read files or ask the catalog: it uses what it knows and
    counts what is still to be checked, to show the list right away even with thousands."""
    warnings, whole, folders = [], [], read_json("carpetas.json", [])
    books = _from_qbittorrent(warnings, whole, not quick)
    books += library.from_engine(_ENGINE["m"], whole)
    pending = sum(x["files"] is None for x in whole)
    skip, loose = _whole_paths(whole, folders)
    books += library.from_folders(folders, {x["ruta"] for x in books} | loose, warnings, skip=[config()["calibre_folder"], *skip])
    # Files without the md5 in their name (aacid of the packages, readable names, your folders): it is worked out from
    # the content, which is exactly the md5 of the catalog. It is kept so as not to do it again.
    if not quick:
        _LIST.update(hechos=0, total=len(books), step="read")
    for i, x in enumerate(books):
        if not quick:
            _LIST["hechos"] = i
        if not re.fullmatch(r"[0-9a-f]{32}", x["clave"] or "") and x.get("existe", True) and x.get("progreso", 1) >= 1:
            x["md5_calc"] = file_md5(x["ruta"], x.get("_st"), quick)
            pending += x["md5_calc"] == ""
    if not quick:
        _LIST["step"] = "titles"
    _load_records()
    if not quick and not warnings:
        _forget_old(books, whole)
    now = time.time()
    missing = list({k for x in books for k in (x["clave"], x.get("md5_calc"))
                   if k and k not in _MY["meta"] and now - _MY["sin_ficha"].get(k, 0) > 7 * 86400})
    if quick:
        pending, missing = pending + len(missing), []
    saved = time.time()
    for i in range(0, len(missing), 2000):
        chunk = missing[i:i + 2000]
        try:
            r = ask_server("/api/identify", {"claves": chunk})
        except RuntimeError:
            warnings.append("Sin conexión con el catálogo: algunos libros salen sin título.")
            break
        _MY["meta"].update(r)
        for k in chunk:  # the catalog does not have it: do not ask again for a week
            if k not in r:
                _MY["sin_ficha"][k] = now
        if time.time() - saved > 15:  # if it is closed halfway, what was asked is not asked again
            _save_records()
            saved = time.time()
    if missing:
        _save_records()
    want = set(read_json("listas.json", {}).get("quiero", {}))
    for x in books:
        x["libro"] = _MY["meta"].get(x["clave"]) or _MY["meta"].get(x.get("md5_calc") or "")
        if not (x["libro"] or {}).get("titulo") and x.get("existe", True) and x.get("progreso", 1) >= 1:
            m = file_meta(x["ruta"], x.get("_st"), quick)  # the catalog does not know it: what the file says
            pending += m is None
            if m:
                x["libro"] = dict(x["libro"] or {}, **m)
                md5 = x["clave"] if re.fullmatch(r"[0-9a-fA-F]{32}", x["clave"] or "") else x.get("md5_calc")
                if md5:
                    x["libro"].setdefault("md5", md5.lower())
                x["libro"].setdefault("extension", x["archivo"].rsplit(".", 1)[-1].lower() if "." in x["archivo"] else "")
        md5 = ((x["libro"] or {}).get("md5") or x.get("md5_calc") or x["clave"] or "").lower()
        # why you have it: you marked it, a rule brought it, it came in the pieces or it is in your folders
        x["motivo"] = ("carpeta" if x["origen"] == "carpeta" else "extra" if x.get("extra") else "quiero" if md5 in want else "reglas")
        x["id"] = _path_id(x["ruta"])
        x["formato"] = (x["archivo"].rsplit(".", 1)[-1].lower() if "." in x["archivo"] else
                        ((x["libro"] or {}).get("extension") or "").lower())
        if not x["formato"] and x.get("existe", True) and x.get("progreso", 1) >= 1:
            if quick and x["ruta"] not in _FORMATS:
                pending += 1
            else:
                x["formato"] = _format_by_content(x["ruta"])  # files without an extension (aacid, md5...)
        x.pop("_st", None)
    if not quick or not pending:
        # Verified: complete files whose content matches a record of the catalog
        # (their md5 is in the catalog, or qBittorrent / the engine already checked their pieces).
        _MY["verificados"] = {m for x in books if x.get("existe", True) and x.get("progreso", 1) >= 1 and x["origen"] != "carpeta"
                               for m in [(x.get("md5_calc") or x["clave"] or "").lower()] if m in _MY["meta"]} | \
                              {x["md5_calc"].lower() for x in books if x.get("md5_calc") and x["md5_calc"] in _MY["meta"]}
        # verified books that have their own cover inside: it can be shared with the catalog
        _MY["con_tapa"] = {m: x["ruta"] for x in books if x.get("existe", True) and x.get("progreso", 1) >= 1
                            and x["formato"] in ("epub", "cbz", "fb2", "mobi", "azw", "azw3", "prc")
                            for m in [((x["libro"] or {}).get("md5") or x.get("md5_calc") or x["clave"] or "").lower()]
                            if m in _MY["verificados"]}
    if not quick:
        _save_every(_MD5S, "md5s.json", 0)
        _save_every(_FILE_META, "metas_archivo.json", 0)
    _MY["whole"] = sorted(whole, key=lambda x: x["name"].lower())
    _MY["rutas"] = {x["ruta"] for x in books}
    _MY["por_id"] = {x["id"]: x["ruta"] for x in books}
    # the id comes from the path, and a finished book gets a readable name: remember which one each id was
    file = {(x["hash"], x["indice"]): x["ruta"] for x in books if x.get("hash") and x.get("indice") is not None}
    _MY.setdefault("archivo_id", {}).update({_path_id(r): k for k, r in file.items()})
    _MY["por_archivo"] = file
    books.sort(key=lambda x: ((x["libro"] or {}).get("titulo") or x["archivo"]).lower())
    return books, warnings, pending


def _forget_old(books, whole):
    """What was remembered of files that are no longer in the list. Versions before 1.5.1 kept the title, the md5 and the
    record of each file of the torrents you share whole: hundreds of thousands, read at every start."""
    used = {k for x in books for k in (x["clave"], x.get("md5_calc")) if k}
    for kind in ("meta", "sin_ficha"):
        if len(_MY[kind]) > 2 * len(used) + 5000:
            _MY[kind] = {k: v for k, v in _MY[kind].items() if k in used}
            _save_records()
    roots = tuple(x["_root"] + os.sep for x in whole if x["_root"])
    for cache, file in ((_MD5S, "md5s.json"), (_FILE_META, "metas_archivo.json")):
        if roots and len(cache["datos"] or ()) > 2 * len(books) + 5000:
            kept = {k: v for k, v in dict(cache["datos"]).items() if not k.startswith(roots)}
            if len(kept) < len(cache["datos"]):
                cache["datos"], cache["cambios"] = kept, cache["cambios"] + 1


# ----------------------------------------------------------------------------- the files of a torrent you share whole
# They are only read when you open that torrent, and shown by pages.

FILES_PAGE = 50
_OPEN = {"hash": None, "key": None, "t": 0, "files": [], "folder": "", "meta": {}, "paths": {}, "lock": threading.Lock()}


def _open_whole(h, via):
    """[(index, name, size, progress)] of a torrent you share whole."""
    if via == "engine":
        return _ENGINE["m"].whole_files(h)
    return [(f.get("index", i), f["name"], f["size"], f["progress"])
            for i, f in enumerate(json.loads(qbit().get(f"/api/v2/torrents/files?hash={h}"))) if f.get("priority", 0) > 0]


def whole_files(h, page=0, text="", titles=False):
    """One page of the files of a torrent you share whole, in the shape of the rows of My Books. titles=True asks the
    catalog for the books of this page that have no title yet."""
    row = next((x for x in _MY.get("whole") or () if x["hash"] == h), None)
    if not row:
        _my_books(quick=True)
        row = next((x for x in _MY["whole"] if x["hash"] == h), None)
        if not row:
            raise RuntimeError("Ese torrent ya no está entre los que compartes completos.")
    with _OPEN["lock"]:  # only the last one you opened is kept
        if _OPEN["hash"] != h or time.time() - _OPEN["t"] > 60:
            _OPEN.update(hash=None, files=[])  # the one before is let go first
            files = sorted(_open_whole(h, row["via"]), key=lambda f: f[1].lower())
            _OPEN.update(hash=h, files=files, t=time.time())
        files = _OPEN["files"]
    words = core.norm(text).split()
    if words:
        files = [f for f in files if all(w in core.norm(f[1]) for w in words)]
    page = max(0, min(int(page), (len(files) - 1) // FILES_PAGE))
    shown = [dict(clave=core.key_of(f[1]) or "", archivo=os.path.basename(f[1]), nombre=f[1], tamano=f[2], progreso=f[3],
                  ruta=os.path.normpath(os.path.join(row["_base"], f[1]))) for f in files[page * FILES_PAGE:(page + 1) * FILES_PAGE]]
    meta, no_title = _OPEN["meta"], [x["clave"] for x in shown if x["clave"] and x["clave"] not in _MY["meta"] and x["clave"] not in _OPEN["meta"]]
    if titles and no_title:
        with contextlib.suppress(RuntimeError):
            found = ask_server("/api/identify", {"claves": no_title}, timeout=15)
            if len(meta) > 5000:
                meta.clear()
            meta.update({k: found.get(k) for k in no_title})
        no_title = []
    if len(_OPEN["paths"]) > 5000:
        _OPEN["paths"].clear()
    for x in shown:
        x["id"], x["libro"] = _path_id(x["ruta"]), _MY["meta"].get(x["clave"]) or meta.get(x["clave"])
        x["existe"] = os.path.exists(x["ruta"])
        x["formato"] = (x["archivo"].rsplit(".", 1)[-1] if "." in x["archivo"] else (x["libro"] or {}).get("extension") or "").lower()
        if x["existe"]:
            _OPEN["paths"][x["id"]] = x["ruta"]
    return {"files": [_slim(x) for x in shown], "page": page, "pages": -(-len(files) // FILES_PAGE), "total": len(files),
            "no_title": len(no_title)}


# ----------------------------------------------------------------------------- calibre
# "Automatically add books from a folder" in calibre deletes the files it takes. So it never gets yours, but a copy.

_CALIBRE = {"error": "", "read": set()}
CALIBRE_NO = "La carpeta de Calibre no puede ser una donde ya tienes libros: Calibre borra lo que toma de ella."
CALIBRE_NOT_EMPTY = "Esa carpeta ya tiene libros, y Calibre los borraría después de tomarlos. Elige una vacía."
CALIBRE_LIBRARY = "Esa es la biblioteca de Calibre. Elige una carpeta aparte y vacía: Calibre toma los libros de ahí."
CALIBRE_NAME = "Calibre no acepta carpetas cuyo nombre empieza con un punto o un guion bajo. Elige otra."
CALIBRE_MARGIN = 2 * 1024 ** 3  # never fill the disk: it stops when this is what is left


def calibre_folder(v, c):
    """The folder for calibre with those settings, checked: calibre deletes what it takes from it, so your books can't be
    in there."""
    v = str(v or "").strip().strip('"')
    if not v:
        return ""
    if not os.path.isabs(v):
        raise ValueError("Escribe la ruta completa de la carpeta de Calibre.")
    v = os.path.normpath(v)
    for mine_too in [c["carpeta"], c["carpeta_piezas"], pieces_folder(), DATA, *read_json("carpetas.json", [])]:
        if mine_too and library.contains(v, mine_too):
            raise ValueError(CALIBRE_NO)
    return v


def check_calibre_folder(v):
    """The same, for a folder that was just chosen. It looks at what is inside: calibre would take all of it and delete it."""
    if os.path.basename(v)[:1] in (".", "_"):
        raise ValueError(CALIBRE_NAME)
    up = v
    while up:  # its library has this file at the top, and calibre keeps a folder for each author below
        if os.path.isfile(os.path.join(up, "metadata.db")):
            raise ValueError(CALIBRE_LIBRARY)
        up = os.path.dirname(up) if os.path.dirname(up) != up else ""
    if _books_inside(v, _my_books(quick=True)[0]):
        raise ValueError(CALIBRE_NO)
    if v not in read_json("calibre_sent.json", {}):  # in one already used, they are copies waiting for calibre
        with contextlib.suppress(OSError), os.scandir(v) as found:
            if any(e.name.rsplit(".", 1)[-1].lower() in library.READABLE and e.is_file() for e in found):
                raise ValueError(CALIBRE_NOT_EMPTY)


def _books_inside(folder, books):
    """Is some of those books in there? By folders, that are far fewer: following each path takes time."""
    return any(library.contains(folder, x) for x in {os.path.dirname(b["ruta"]) for b in books if b["ruta"]})


def _calibre_ids(x):
    """All the ways to call the same book: it can get its md5 or its record later, and it must not be copied twice."""
    return {str(k).lower() for k in (x["clave"], x.get("md5_calc"), (x["libro"] or {}).get("md5")) if k} or {x["id"]}


def give_to_calibre():
    """Leaves in the folder for calibre a copy of each finished book you chose, only once. How many it copied."""
    folder = config()["calibre_folder"]
    if not folder:
        return 0
    if not os.path.isdir(folder):  # a drive that is not connected: it is not created somewhere else
        _CALIBRE["error"] = "missing"
        return 0
    sent = read_json("calibre_sent.json", {})
    done = sent.setdefault(folder, {"books": 0, "ids": []})
    ids = set(done["ids"])

    def pending(books):
        return [x for x in books if x["motivo"] in ("quiero", "reglas") and x.get("existe", True) and x.get("progreso", 1) >= 1
                and not ids & _calibre_ids(x)]
    books = _my_books(quick=True)[0]
    if _books_inside(folder, books):  # also extras, donated and the ones already copied: calibre deletes them all the same
        _CALIBRE["error"] = "inside"
        return 0
    new = pending(books)
    if any(x["id"] not in _CALIBRE["read"] and not ((x["libro"] or {}).get("titulo") and x["formato"]) for x in new):
        new = pending(my_books()[0])  # with its title and format, that may need to open the file or ask the catalog
        _CALIBRE["read"].update(x["id"] for x in new)
    n, saved, error = 0, time.time(), ""
    try:
        for x in new:
            if config()["calibre_folder"] != folder:
                break
            if x["formato"] not in library.READABLE or ids & _calibre_ids(x):
                continue
            if shutil.disk_usage(folder).free - (x["tamano"] or 0) < CALIBRE_MARGIN:
                error = "space"
                break
            try:
                with _RENAMING["lock"]:  # it may be getting its readable name right now
                    library.copy_book(x["ruta"], folder, readable_name(x["libro"], x["formato"]) or
                                      (_clean(os.path.splitext(x["archivo"])[0]) or x["id"]) + "." + x["formato"])
            except OSError as e:
                if not isinstance(e, FileNotFoundError):  # that one was renamed a moment ago: next time
                    error = "write"
                continue
            ids |= _calibre_ids(x)
            done["books"], n = done["books"] + 1, n + 1
            if time.time() - saved > 5:
                done["ids"], saved = sorted(ids), time.time()
                save_json("calibre_sent.json", sent)
    finally:
        if n:
            done["ids"] = sorted(ids)
            save_json("calibre_sent.json", sent)
    _CALIBRE["error"] = error
    return n


def calibre_status():
    """For Settings. "problem" and not "error": the page takes any answer with "error" as a request that failed."""
    folder = config()["calibre_folder"]
    return {"folder": folder, "problem": _CALIBRE["error"] if folder else "",
            "books": (read_json("calibre_sent.json", {}).get(folder) or {}).get("books", 0)}


def _follow_calibre():
    while True:
        time.sleep(60)
        _no_error(give_to_calibre)


# The list already made: My Books opens at once with this and is brought up to date behind the scenes.
# "v" changes when the list changes; it starts with the time, so that it is another one if the app was closed.
_LIST = {"json": None, "firma": None, "v": int(time.time()), "t": 0, "hilo": None, "hechos": 0, "total": 0, "step": "read"}
_LIST_LOCK = threading.Lock()
_QUICK = {"lock": threading.Lock(), "start": 0, "pending": 1}
_LISTS = threading.Lock()  # lists.json is read, changed and saved in one go
# What the page uses of each book: with 50,000 books, everything else would be tens of MB for each look
_ROW = ("id", "clave", "md5_calc", "archivo", "ruta", "origen", "hash", "extra", "tamano", "progreso", "existe", "torrent",
        "formato", "motivo")
_ROW_BOOK = ("md5", "titulo", "autor", "anio", "idiomas", "extension", "portada", "isbn", "isbn13")


def _slim(x):
    out = {k: x[k] for k in _ROW if x.get(k) or k in ("archivo", "tamano", "progreso", "existe", "formato")}
    if x.get("libro"):
        out["libro"] = {k: x["libro"][k] for k in _ROW_BOOK if x["libro"].get(k)}
    return out


def _publish_list(books, warnings, whole=()):
    signature = hash(tuple([(x["id"], round(x["progreso"], 2), x["existe"], x["motivo"], (x["libro"] or {}).get("titulo"))
                        for x in books] + [(x["hash"], round(x["progress"], 2), x["files"], x["state"]) for x in whole] + warnings))
    steps = [", ".join(json.dumps(_slim(x), ensure_ascii=False) for x in books[i:i + 500]) for i in range(0, len(books), 500)]
    shown = [{k: v for k, v in x.items() if not k.startswith("_")} for x in whole]
    body = ('"libros": [' + ", ".join(steps) + '], "whole": ' + json.dumps(shown, ensure_ascii=False) +
            ', "avisos": ' + json.dumps(warnings, ensure_ascii=False)).encode("utf-8", "replace")
    with _LIST_LOCK:
        _LIST["json"] = body
        if signature != _LIST["firma"]:
            _LIST["firma"], _LIST["v"] = signature, _LIST["v"] + 1


def _refresh_list():
    try:
        with _FULL_CHECK:
            books, warnings, _ = _my_books()
            whole = _MY["whole"]
        _publish_list(books, warnings, whole)
    finally:
        _LIST["t"] = time.time()


def list_state():
    h = _LIST["hilo"]
    return {"revisando": bool(h and h.is_alive()), "hechos": _LIST["hechos"], "total": _LIST["total"], "step": _LIST["step"], "v": _LIST["v"]}


def book_list(fresh=False, seen=None):
    """The JSON of My Books. It answers with the last list and checks it behind the scenes; the first time (or with
    fresh=True) it makes a quick one without opening files. If the page has already "seen" this version, it is not sent."""
    pending = 1
    if fresh or _LIST["json"] is None:
        asked = time.monotonic()
        with _QUICK["lock"]:  # one at a time: with hundreds of thousands of files each list takes hundreds of MB
            if _QUICK["start"] <= asked:  # if not, one that started after this request is ready: it is just as fresh
                start = time.monotonic()
                books, warnings, pending = _my_books(quick=True)
                _publish_list(books, warnings, _MY["whole"])
                _QUICK.update(start=start, pending=pending)
                if not pending:
                    _LIST["t"] = time.time()
            pending = _QUICK["pending"]
    with _LIST_LOCK:
        h = _LIST["hilo"]
        if not (h and h.is_alive()) and pending and (fresh or time.time() - _LIST["t"] > 5):
            _LIST["hilo"] = threading.Thread(target=_refresh_list, daemon=True)
            _LIST["hilo"].start()
        body, state = _LIST["json"], list_state()  # together: the version is the one of THIS list
    state = json.dumps(dict(state, carpetas=read_json("carpetas.json", []), same=str(state["v"]) == seen),
                       ensure_ascii=False).encode("utf-8", "replace")
    return state if str(_LIST["v"]) == seen and b'"same": true' in state else b"{" + body + b", " + state[1:]


# ----------------------------------------------------------------------------- archivos locales

_FIND_ID = {"lock": threading.Lock(), "t": 0}


def path_of_id(i):
    path = _OPEN["paths"].get(i)  # a file of the whole torrent you are looking at
    if path and os.path.exists(path):
        return path
    path = _MY.get("por_id", {}).get(i)
    if not path or not os.path.exists(path):
        with _FIND_ID["lock"]:  # many covers ask at once: look again only once
            if time.time() - _FIND_ID["t"] > 3 or not _MY.get("por_id"):
                _my_books(quick=True)
                _FIND_ID["t"] = time.time()
        path = _MY["por_id"].get(i) or _MY["por_archivo"].get(_MY["archivo_id"].get(i))
    if not path or not os.path.exists(path):
        raise RuntimeError("Ese libro no está (¿sigue bajando o lo moviste?).")
    return path


_FORMATS = {}


def _format_by_content(path):
    if path in _FORMATS:
        return _FORMATS[path]
    f = ""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
        if head[60:68] == b"BOOKMOBI":
            f = "mobi"
        elif head[:4] == b"AT&T" and b"DJVM" in head[:16] or head[:8] == b"AT&TFORM":
            f = "djvu"
        elif head[:4] == b"ITOL":
            f = "lit"
        elif head[:4] == b"Rar!":
            f = "cbr"
        elif head[:5] == b"{\\rtf":
            f = "rtf"
        elif head[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            f = "doc"
        else:
            t = reader.real_type(path)
            f = {"imagen": "jpg", "otro": ""}.get(t, t)
            if f == "" and head[:2] == b"PK":
                f = "zip"
    except OSError:
        pass
    _FORMATS[path] = f
    return f


def open_file(path, folder):
    """Opens a downloaded book (or its folder). Only paths that came out of my_books(), and only formats to read."""
    path = os.path.normpath(path)
    if path not in _MY["rutas"] and path not in _OPEN["paths"].values():
        _my_books(quick=True)
        if path not in _MY["rutas"]:
            raise RuntimeError("Ese archivo no es de tus libros.")
    if not os.path.exists(path):
        raise RuntimeError("El archivo todavía no está en disco (¿sigue bajando?).")
    if not folder and path.rsplit(".", 1)[-1].lower() not in library.READABLE:
        raise RuntimeError("Por seguridad solo abro formatos de libro; usa «Mostrar en carpeta».")
    import subprocess
    if sys.platform.startswith("win"):
        if folder:
            subprocess.Popen(["explorer", "/select,", path])
        else:
            os.startfile(path)  # noqa: S606 - you asked for it with the button
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path] if folder else ["open", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path) if folder else path])


# ----------------------------------------------------------------------------- HTTP local

def ui_page():
    directory = os.path.join(HERE, "ui")
    if not os.path.isdir(directory):  # LastShelf.exe carries the page already put together (windows/app_zip.py)
        with open(os.path.join(HERE, "ui.html"), "rb") as fh:
            return fh.read()

    def include(mark):
        name = mark.group(1).decode("ascii")
        with open(os.path.join(directory, name), "rb") as fh:
            return fh.read()

    with open(os.path.join(directory, "index.html"), "rb") as fh:
        return re.sub(rb"^<!-- include: ([a-z][a-z0-9.-]*) -->\n", include, fh.read(), flags=re.M)


def book_ids(md5s):
    """The books of a link from the website (#get/…): your book first, then the ones that come with it."""
    if not isinstance(md5s, list) or not 0 < len(md5s) <= 501 \
            or not all(isinstance(m, str) and re.fullmatch(r"[0-9a-f]{32}", m) for m in md5s):
        raise ValueError("md5s: 1 to 501 ids of 32 hexadecimal characters")
    return list(dict.fromkeys(md5s))


def _title_later(md5s):
    """The titles that the page did not know. The books are already in the list: a slow catalog does not hold them back."""
    info = ask_server("/api/identify", {"claves": md5s}, timeout=60)
    with _LISTS:
        lists = read_json("listas.json", {})
        want = lists.setdefault("quiero", {})
        for m in md5s:
            if want.get(m) == "" and info.get(m):
                want[m] = f"{info[m].get('titulo') or ''} — {info[m].get('autor') or ''}"[:120]
        save_json("listas.json", lists)


def want_books(md5s, titles=None):
    """Adds them to «Want». Of the ones that come with your book, those you marked «No» are left out."""
    md5s, titles, unnamed = book_ids(md5s), titles if isinstance(titles, dict) else {}, []
    with _LISTS:  # two changes at once: neither is lost
        lists = read_json("listas.json", {})
        want, no = lists.setdefault("quiero", {}), lists.setdefault("no_quiero", {})
        no.pop(md5s[0], None)
        for m in md5s:
            if m not in no and m not in want:
                want[m] = str(titles.get(m) or "")[:120]
                unnamed += [] if want[m] else [m]
        save_json("listas.json", lists)
    if unnamed:
        threading.Thread(target=_no_error, args=(_title_later, unnamed), daemon=True).start()
    return lists


def _rules_ask_for(md5):
    """Does a rule ask for that book, even if it is no longer in «Want»? In doubt (the catalog does not answer), yes."""
    rules = core.Rules(PLANS.final_rules())
    if not rules.may_ask_for({"md5": md5}):
        return False
    _load_records()
    book = _MY["meta"].get(md5) or (_no_error(lambda: ask_server("/api/identify", {"claves": [md5]}, timeout=8)) or {}).get(md5) or {}
    return rules.may_ask_for(dict(book, md5=md5))


def stop_book(md5):
    """A book that you took out of «Want» and is still coming: it stops, without touching what is ready or what others need.
    False if nothing stopped. If its file stays on the disk, it says in which folder, and if it is whole. {"rule": True}: it
    goes on, because a rule of yours asks for it too."""
    m, goes_on = _ENGINE["m"], {"rule": True, "stays": None}
    if m and any(any(m.coming(h, md5)) for h in list(m.jobs)) and _rules_ask_for(md5):
        return goes_on
    stopped = [x for x in [m.cancel(h, md5) for h in list(m.jobs)] if x] if m else []
    if stopped:
        _MY_PIECES["t"] = 0
        return next((x for x in stopped if x["stays"]), stopped[0])
    x = PLANS.books(read_json("plan.json", None) or {}).get(md5) or {}
    h = x.get("btih") or ""
    qb = qbit_to_read() if x.get("estado") == "listo" else None
    info = qb.info(h) if qb else None
    if not info or info.get("category") != (config()["categoria"] or "lastshelf"):  # one of yours: we do not touch it
        return False
    known, files = read_json("nombres.json", {}), qb.files(h)
    ids = [f.get("index", n) for n, f in enumerate(files)]
    half = [i for i, f in zip(ids, files) if f.get("priority") and f.get("progress", 0) < 1 and md5 in (core.key_of(f["name"]), known.get(f"{h}:{i}"))]
    if not half:
        return False
    if _rules_ask_for(md5):
        return goes_on
    qb.priority(h, half, 0)
    if not any(f.get("priority") for i, f in zip(ids, files) if i not in half):
        qb.stop(h)
    return True


# What comes inside a book cannot run anything on this page.
BOOK_CSP = "default-src 'self' data:; script-src 'none'; object-src 'none'; style-src 'self' 'unsafe-inline' data:; img-src 'self' data:; font-src 'self' data:"


class Local(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def end_headers(self):
        # another website cannot put the app inside its own page to make you click on it without knowing
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Content-Security-Policy", "frame-ancestors 'self'")
        if PROCESS["lock"]:
            self.send_header("Last-Shelf-Lock", "1")
        super().end_headers()

    def foreign(self):
        """Does another website ask? Browsers say so in Sec-Fetch-Site; the ones that do not, at least in Origin."""
        site, origin = self.headers.get("Sec-Fetch-Site"), self.headers.get("Origin")
        if site or not origin:
            return site in ("cross-site", "same-site")
        try:
            p = urllib.parse.urlparse(origin)
            name = p.netloc.lower()
        except ValueError:
            return True
        ours = {(self.headers.get(h) or "").strip().lower() for h in ("Host", "X-Forwarded-Host")}
        return name not in ours - {""} and (p.hostname or "") not in os.environ.get("LASTSHELF_ALLOWED_HOSTS", "").lower().split()

    def handle(self):
        with contextlib.suppress(ConnectionError):  # the page went away before the answer: nothing is wrong
            super().handle()

    def log_message(self, *a):
        pass

    def respond(self, obj, code=200, kind="application/json; charset=utf-8"):
        data = obj if isinstance(obj, bytes) else json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        if len(data) > 1 << 16 and kind.startswith(("application/json", "text/")) and "gzip" in (self.headers.get("Accept-Encoding") or ""):
            data = gzip.compress(data, 1)
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, max-age=600" if kind.startswith("image/") else "no-store")
        self.end_headers()
        self.wfile.write(data)

    def authorized(self):
        """The browser's basic login, only if a user and a password were set."""
        if not ACCESS["clave"]:
            # Without a password we only answer on this computer, and only when called by one of its names: a website
            # can point its own domain to 127.0.0.1 and use the app as if it were part of that site.
            h = (self.headers.get("Host") or "").strip().lower()
            h = h[1:].split("]")[0] if h.startswith("[") else h.rsplit(":", 1)[0]
            if h in ("127.0.0.1", "localhost", "::1") or h in os.environ.get("LASTSHELF_ALLOWED_HOSTS", "").lower().split():
                return True
            self.close_connection = True
            self.respond({"error": "open the app at http://127.0.0.1"}, 403)
            return False
        import base64
        import hmac
        h = self.headers.get("Authorization") or ""
        if h.startswith("Basic "):
            try:
                u, _, c = base64.b64decode(h[6:]).decode("utf-8").partition(":")
            except ValueError:
                u = c = ""
            if hmac.compare_digest(u.encode(), ACCESS["usuario"].encode()) and hmac.compare_digest(c.encode(), ACCESS["clave"].encode()):
                return True
        time.sleep(1)  # slows down whoever is trying passwords
        body = "Hace falta usuario y contraseña.".encode("utf-8")
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="The Last Shelf", charset="UTF-8"')
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return False

    def do_GET(self):
        self.path = inner_route(self.path)
        if not self.authorized():
            return
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith("/api/") and self.foreign():
            return self.respond({"error": "petición de otra página"}, 403)
        try:
            if u.path in ("/", "/index.html"):
                return self.respond(ui_page().replace(b"<body>", b"<body data-app>", 1), kind="text/html; charset=utf-8")
            if u.path == "/api/info":
                try:
                    info = ask_server("/api/info", timeout=15)
                    info["servidor_ok"] = True
                except Exception as e:  # noqa: BLE001 - also half an answer, or a page of the network: the app works the same
                    info = {"nombre": "The Last Shelf", "servidor_ok": False, "servidor_error": str(e)}
                info["local"], info["damaged"] = True, damaged_files(True)
                return self.respond(info)
            if u.path == "/api/outside":  # the torrents that you shared by yourself: do they go in the stats?
                return self.respond({"ask": _no_error(outside_question) or 0})
            if u.path.startswith("/api/portada_md5/"):
                md5_p = u.path.split("/")[3]
                r = server_cover(md5_p)
                if not r and md5_p.lower() in (_MY.get("con_tapa") or {}):
                    _offer_cover(md5_p)
                if not r:
                    return self.respond({"error": "sin portada"}, 404)
                return self.respond(r[0], kind=r[1])
            if u.path == "/api/portada_md5":
                r = get_cover((urllib.parse.parse_qs(u.query).get("u") or [""])[0])
                if not r:
                    return self.respond({"error": "sin portada"}, 404)
                self.send_response(200)
                self.send_header("Content-Type", r[1])
                self.send_header("Content-Length", str(len(r[0])))
                self.send_header("Cache-Control", "max-age=2592000")
                self.end_headers()
                return self.wfile.write(r[0])
            if u.path == "/api/comunidad/yo":
                if not _community_token():
                    return self.respond({"sin_cuenta": True})
                return self.respond(dict(community("/api/c/me"), token=_community_token()))
            if u.path.startswith("/api/c/map"):  # public: without saying who asks
                return self.respond(ask_server(u.path, timeout=30))
            if u.path.startswith("/api/c/"):
                return self.respond(community(u.path + ("?" + u.query if u.query else "")))
            if u.path == "/api/buscar" or u.path.startswith("/api/libro/"):
                return self.respond(ask_server(u.path + ("?" + u.query if u.query else ""), timeout=45))
            if u.path == "/api/listas":
                lists = read_json("listas.json", {})
                return self.respond({k: lists.get(k) or {} for k in ("quiero", "no_quiero")})
            if u.path == "/api/reglas":
                rules = read_json("reglas.json", {})
                return self.respond({k: rules.get(k) or [] for k in ("incluir", "excluir", "siempre")})
            if u.path == "/api/config":
                c = config()
                for k in ("qbit_clave", "servidor_clave"):
                    c[k] = "•••" if c.get(k) else ""
                return self.respond(c)
            if u.path == "/api/calibre":
                return self.respond(calibre_status())
            if u.path == "/api/update":
                now = bool(urllib.parse.parse_qs(u.query).get("now"))
                return self.respond(check_update(now, 12 if now else 30))  # somebody is waiting in front of the button
            if u.path == "/api/tarea":
                return self.respond(TASK.state())
            if u.path == "/api/plan":
                return self.respond(PLANS.summary())
            if u.path == "/api/transferencia":  # total speed for the header; the page asks for it every 5 s
                return self.respond(transfer())
            if u.path == "/api/piezas":
                import motor_piezas as mp
                m = _ENGINE["m"]
                e = m.status() if m else {"torrents": [], "subido_total": 0}
                md5s = md5s_of_pieces(m) if m else {}
                blocks = {}  # which block of how many you donate of each torrent, to name it in the table
                for k, v in _kept_blocks().items():
                    h, b = k.split(":")
                    blocks.setdefault(h.lower(), []).append([int(b), v.get("de") or 1])
                for x in e["torrents"]:
                    x["libros_md5"] = md5s.get(x["btih"], [])
                    x["bloques"] = sorted(blocks.get(x["btih"].lower(), []))
                e.update(disponible=mp.available(), encendido=m is not None, log=_ENGINE["log"][-50:],
                         carpeta=pieces_folder())
                return self.respond(e)
            if u.path == "/api/adoptar":
                return self.respond(ask_server(u.path + ("?" + u.query if u.query else ""), timeout=30))
            if u.path == "/api/mis_libros/files":  # of a torrent you share whole
                q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
                return self.respond(whole_files((q.get("torrent") or "").lower(), int(q.get("page") or 0), q.get("q") or "",
                                                bool(q.get("titles"))))
            if u.path == "/api/mis_libros":
                q = urllib.parse.parse_qs(u.query)
                if q.get("status"):
                    return self.respond(list_state())
                return self.respond(book_list(bool(q.get("fresh")), (q.get("v") or [None])[0]), kind="application/json; charset=utf-8")
            if u.path.startswith("/api/tapa_md5/"):  # the cover that your copy of that book has, if you have it
                torrent_path = (_MY.get("con_tapa") or {}).get(u.path.split("/")[3].lower())
                r = cover_in_file(torrent_path) if torrent_path else None
                if not r:
                    return self.respond({"error": "sin portada"}, 404)
                return self.respond(r[0], kind=r[1])
            if u.path.startswith("/api/tapa_local/"):
                r = cover_in_file(path_of_id(u.path.split("/")[3]))
                if not r:
                    return self.respond({"error": "sin portada"}, 404)
                return self.respond(r[0], kind=r[1])
            if u.path.startswith("/api/lector/"):
                path = path_of_id(u.path.split("/")[3])
                return self.respond(reader.reader_info(path))
            if u.path.startswith("/save/"):  # the book file as a download, for your own reader or from another device
                path = path_of_id(u.path.split("/")[2])
                name = os.path.basename(path)
                ascii_ = re.sub(r'[^A-Za-z0-9 ._()-]', "_", name) or "book"
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(os.path.getsize(path)))
                self.send_header("Content-Disposition", f"attachment; filename=\"{ascii_}\"; "
                                                        f"filename*=UTF-8''{urllib.parse.quote(name)}")
                self.end_headers()
                with open(path, "rb") as fh:
                    shutil.copyfileobj(fh, self.wfile, 1024 * 1024)
                return
            if u.path.startswith("/archivo/"):
                path = path_of_id(u.path.split("/")[2])
                ext = reader.real_type(path)
                if ext not in ("pdf", "txt", "imagen", "html", "fb2"):
                    return self.respond({"error": "formato no soportado"}, 415)
                with open(path, "rb") as fh:  # a scan can take GBs: it is sent as it is read, never held whole
                    if ext == "fb2":
                        book, kind = io.BytesIO(reader.fb2_to_html(fh.read())), "text/html; charset=utf-8"
                    elif ext == "imagen":
                        book, kind = fh, {b"\x89P": "image/png", b"GI": "image/gif", b"RI": "image/webp"}.get(fh.read(2), "image/jpeg")
                    elif ext == "html":
                        book, kind = fh, "text/html; charset=utf-8"
                    else:
                        book, kind = fh, reader.MIME[ext]
                    size = book.seek(0, os.SEEK_END)
                    book.seek(0)
                    self.send_response(200)
                    self.send_header("Content-Type", kind)
                    self.send_header("Content-Length", str(size))
                    self.send_header("Content-Disposition", "inline")
                    if ext != "pdf":
                        self.send_header("Content-Security-Policy", BOOK_CSP)
                    self.end_headers()
                    shutil.copyfileobj(book, self.wfile, 1024 * 1024)
                return
            if u.path.startswith("/libro/"):
                _, _, i, inner = u.path.split("/", 3)
                q = urllib.parse.parse_qs(u.query)
                size = float((q.get("t") or ["100"])[0])
                dark = (q.get("o") or ["0"])[0] == "1"
                path = path_of_id(i)
                data, kind = reader.book_part(path, urllib.parse.unquote(inner), size, dark)
                if data is None:
                    return self.respond({"error": "no está en el libro"}, 404)
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Content-Security-Policy", BOOK_CSP)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return self.wfile.write(data)
            if u.path == "/api/my-seeders":
                return self.respond(my_seeders())
            if u.path == "/api/seeders":  # today's, for the torrents of a book: matched here with the public map
                paths = urllib.parse.parse_qs(u.query).get("path") or []
                return self.respond({"seeders": {p: _seeders_on_map("", p) for p in paths[:50]}})
            if u.path == "/api/mis_piezas":
                data, updating = my_pieces_now()
                return self.respond({"torrents": data, "updating": updating})
            if u.path == "/api/share-mine":
                return self.respond(mine_state())
            if u.path == "/api/extras":
                return self.respond(extras_state())
            if u.path == "/api/background":
                can = _can_background()
                return self.respond({"available": can, "hidden": PROCESS["fondo"], "tray": bool(RUNTIME),
                                       "autostart": can and starts_with_windows()})
            if u.path == "/api/metodo":  # what downloads right now; it never fails, even without qBittorrent
                import motor_piezas as mp
                active = method()
                if active == "qbittorrent" or qbit_used():
                    _qbit_up_soon()
                q = {k: _QBIT_UP[k] for k in ("ok", "version", "error")} if _QBIT_UP["ok"] is not None else None
                return self.respond({"elegido": config().get("metodo_descarga") or "auto", "activo": active,
                                       "motor": mp.available(), "qbit_usado": qbit_used(), "qbit": q,
                                       "carpeta": engine_folder()})
            if u.path == "/api/qbit/estado":
                return self.respond(qbit_status())
            self.respond({"error": "ruta desconocida"}, 404)
        except Exception as e:  # noqa: BLE001
            self.respond({"error": str(e)}, 502 if isinstance(e, RuntimeError) else 500)

    def do_POST(self):
        self.path = inner_route(self.path)
        if not self.authorized():
            return
        if self.foreign():
            return self.respond({"error": "petición de otra página"}, 403)  # another open website cannot drive your program
        u = urllib.parse.urlparse(self.path)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            b = json.loads(self.rfile.read(n) or b"{}")
            if u.path == "/api/comunidad/registro":
                return self.respond(community_join(str(b.get("apodo") or "")))
            if u.path == "/api/comunidad/token":
                return self.respond(community_use_token(b.get("token")))
            if u.path == "/api/comunidad/salir":
                save_json("comunidad.json", {})
                with contextlib.suppress(OSError):  # you asked to delete the key: from its copy too
                    os.remove(data_path("comunidad.json") + ".bak")
                return self.respond({"ok": True})
            if u.path == "/api/damaged":  # you read the notice
                with _WRITING:  # only the ones that were in the notice
                    save_json("damaged.json", [x for x in damaged_files() if "kept" in b and x["kept"] not in b["kept"]])
                return self.respond({"ok": True})
            if u.path.startswith("/api/c/") and u.path != "/api/c/registro":
                return self.respond(community(u.path, b))
            if u.path == "/api/listas":
                if "md5s" in b:
                    return self.respond(want_books(b["md5s"], b.get("titles")))
                md5, listing = str(b.get("md5") or "").lower(), b.get("lista")
                if not re.fullmatch(r"[0-9a-f]{32}", md5):
                    raise ValueError("md5: 32 caracteres hexadecimales")
                with _LISTS:  # two changes at once: neither is lost
                    lists = read_json("listas.json", {"quiero": {}, "no_quiero": {}})
                    for k in ("quiero", "no_quiero"):
                        lists.setdefault(k, {}).pop(md5, None)
                    if b.get("accion") != "quitar" and listing in ("quiero", "no_quiero"):
                        lists[listing][md5] = b.get("desc", "")
                    save_json("listas.json", lists)
                r = md5 not in lists.get("quiero", {}) and _no_error(stop_book, md5) or {}
                r = r if isinstance(r, dict) else {"stays": None}
                return self.respond(dict(lists, stopped=bool(r) and not r.get("rule"), rule=bool(r.get("rule")), stays=r if r.get("stays") else None))
            if u.path == "/api/titles":
                return self.respond(ask_server("/api/identify", {"claves": book_ids(b.get("md5s"))}))
            if u.path == "/api/reglas":
                rules = {k: [r for r in b.get(k) or [] if says_something(r)] for k in ("incluir", "excluir", "siempre")}
                core.Rules(rules)  # valida
                save_json("reglas.json", rules)
                return self.respond(rules)
            if u.path == "/api/background":  # {"autostart": true/false} | {"action": "hide" | "quit"}
                if not _can_background():
                    raise RuntimeError("Solo en Windows y abierto en tu propia computadora.")
                if "autostart" in b:
                    starts_with_windows(bool(b["autostart"]))
                if b.get("action") == "hide" and not PROCESS["fondo"] and not RUNTIME:
                    open_in_background()
                    quit_app()
                elif b.get("action") == "quit":
                    quit_app()
                return self.respond({"ok": True, "autostart": starts_with_windows()})
            if u.path == "/api/update":
                return self.respond(install_update())
            if u.path == "/api/config" and list(b) == ["donar_gb"]:  # the limit of "Donate space", from its own box
                set_config(donar_gb=donate_gb(b["donar_gb"]))
                return self.respond({"ok": True})
            if u.path == "/api/config":
                c = config()
                if b.get("metodo_descarga", "auto") not in METHODS:
                    raise ValueError("download_method: auto, engine, qbittorrent")
                got = [k for k in DEFAULTS if k in b and not (k in ("qbit_clave", "servidor_clave") and b[k] == "•••")]
                c.update({k: b[k] for k in got})
                c["donar_gb"] = donate_gb(c.get("donar_gb"))
                c["donate_skip"] = donate_skip(c.get("donate_skip"))
                _check_settings(c, config())
                c["calibre_folder"] = calibre_folder(c["calibre_folder"], c)
                if c["calibre_folder"] and c["calibre_folder"] != config()["calibre_folder"]:
                    check_calibre_folder(c["calibre_folder"])
                    _check_folder(c["calibre_folder"])
                    _CALIBRE["error"] = ""
                set_config(**{k: c[k] for k in got})  # the checks can take a minute: nothing else of what was read
                _QBIT_UP["ok"] = None  # the address or the password may have changed
                _MY_PIECES["t"] = 0
                _TRANSFER.update(qb=None, fallo=0)  # /api/transfer logs in again with the new ones
                inst = (read_json("instalacion.json", {}) or {}).get("id")
                if "apodo_en_mapa" in b and inst and c.get("estadisticas_anonimas", False):
                    threading.Thread(target=_no_error, args=(_report_pieces, inst), daemon=True).start()
                return self.respond({"ok": True})
            if u.path == "/api/share-mine":  # {"action": "scan" | "start" | "stop"}
                if b.get("action") == "stop":
                    stop_mine()
                else:
                    TASK.start("Share my folders", {"scan": task_scan_mine, "start": task_start_mine}[b["action"]])
                return self.respond({"ok": True})
            if u.path == "/api/carpetas":
                c = os.path.normpath(str(b.get("carpeta") or "").strip().strip('"'))
                if b.get("accion") == "quitar":
                    cs = change_json("carpetas.json", [], lambda cs: [x for x in cs if x != c])
                else:
                    if not os.path.isabs(c):  # empty, or a name: it would be a folder of the program
                        raise ValueError("Escribe la ruta completa de la carpeta.")
                    if not os.path.isdir(c):
                        raise RuntimeError(f"No existe la carpeta {c}")
                    if config()["calibre_folder"] and library.contains(config()["calibre_folder"], c):
                        raise ValueError(CALIBRE_NO)
                    cs = add_folder(c)
                return self.respond({"carpetas": cs})
            if u.path == "/api/extras/remove":
                TASK.start("Remove extras", task_remove_extras)
                return self.respond({"ok": True})
            if u.path == "/api/renombrar":
                TASK.start("Nombres legibles", lambda t: rename_all(t.write))
                return self.respond({"ok": True})
            if u.path == "/api/abrir":
                open_file(str(b.get("ruta") or ""), bool(b.get("carpeta")))
                return self.respond({"ok": True})
            if u.path == "/api/piezas/stays":  # before asking whether to stop donating them: what is not going to be deleted
                hs, m = [str(h).lower() for h in b.get("btihs") or []], _ENGINE["m"]
                xs = [x for x in (m.what_stays(h) for h in hs) if x] if m else []
                folders = sorted({x["folder"] for x in xs})
                with contextlib.suppress(ValueError):  # in two drives: the first one
                    folders = [os.path.commonpath(folders)] if folders else []
                return self.respond({"n": len(xs), "bytes": sum(x["bytes"] for x in xs), "folder": folders[0] if folders else None,
                                     "deletes": len(xs) < len(hs) or any(x["deletes"] for x in xs)})
            if u.path == "/api/piezas/quitar":
                h, m = str(b.get("btih") or "").lower(), engine()
                lent = m.is_lent(h)
                folder, half = m.remove(h)
                _MY_PIECES["t"] = 0
                if folder and os.path.isdir(folder) and not lent:  # the books stay: keep them in My Books
                    add_folder(folder)
                return self.respond({"ok": True, "carpeta": folder, "half": half})
            if u.path == "/api/qbit/probar":
                return self.respond({"version": qbit().version})
            if u.path == "/api/plan/auto":
                PLANS.auto(on=bool(b.get("on")), state="downloading" if b.get("on") else "stopped", moved=time.time())
                return self.respond({"ok": True})
            if u.path == "/api/plan":
                TASK.start("Calcular plan", lambda t: PLANS.calculate(t, bool(b.get("contenedores"))))
                return self.respond({"ok": True})
            if u.path == "/api/descargar":
                name = "Enviar a qBittorrent" if method(True) == "qbittorrent" else "Descargar libros"
                n = int(b.get("max_torrents") or 0)
                if b.get("check"):  # the page: it makes the plan again if your list or your rules changed
                    TASK.start(name, lambda t: PLANS.check_and_send(t, n, bool(b.get("contenedores"))))
                else:
                    TASK.start(name, lambda t: PLANS.send(t, n))
                return self.respond({"ok": True, "tarea": name})
            if u.path == "/api/donar":
                gb = donate_gb(b.get("gb"))  # a number >= 0 or 400, before starting anything
                TASK.start("Donar espacio", lambda t: task_donate(t, float(gb)))
                with contextlib.suppress(OSError):  # remembered for the next time; if it cannot be, the donation goes on
                    set_config(donar_gb=gb)
                return self.respond({"ok": True})
            if u.path == "/api/qbit/quitar":  # without deleting files: deleteFiles=false, always
                h = (b.get("hash") or "").lower()
                if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", h):
                    raise ValueError("hash inválido")
                qb = qbit()
                info = (json.loads(qb.get(f"/api/v2/torrents/info?hashes={h}")) or [{}])[0]
                qb.post("/api/v2/torrents/delete", {"hashes": h, "deleteFiles": "false"})
                forget_qbit_status(h)
                adopted = read_json("adopted.json", {})
                if adopted.pop(h, None) is not None:
                    save_json("adopted.json", adopted)
                # so that its books stay in My Books: its folder becomes one of your folders. Not the ones you lent space to:
                # they were never your books, and there can be thousands
                folder = os.path.normpath(info.get("content_path") or "")
                saved = False
                if folder and os.path.isdir(folder) and not (info.get("category") or "").endswith((DONATED, "-donado")):
                    add_folder(folder)
                    saved = True
                return self.respond({"ok": True, "carpeta": folder if saved else None})
            if u.path == "/api/sembrar":
                return self.respond(seed_whole(b.get("magnet") or "", b.get("btih") or ""))
            if u.path == "/api/inventario":
                TASK.start("Inventario", lambda t: task_inventory(t, b.get("carpeta", "")))
                return self.respond({"ok": True})
            if u.path == "/api/tarea/parar":
                TASK.stop.set()
                return self.respond({"ok": True})
            self.respond({"error": "ruta desconocida"}, 404)
        except Exception as e:  # noqa: BLE001
            self.respond({"error": str(e)}, 400 if isinstance(e, (ValueError, KeyError)) else 500)


# ---------------------------------------------------------------- background and starting with Windows
STARTUP_KEY = os.environ.get("LASTSHELF_RUN_KEY") or r"Software\Microsoft\Windows\CurrentVersion\Run"
PROCESS = {"srv": None, "puerto": 8765, "fondo": False, "local": False, "lock": None}


def _background_command():
    """How to open this same program without a window or a browser."""
    me = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(__file__)]
    return me + ["--background"] + (["--port", str(PROCESS["puerto"])] if PROCESS["puerto"] != 8765 else [])


def _can_background():
    return sys.platform == "win32" and PROCESS["local"]


def starts_with_windows(turn=None):
    """Does it open when you log in to Windows? turn=True/False changes it (only for your user, no permissions needed)."""
    import subprocess
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
        if turn:
            winreg.SetValueEx(k, "TheLastShelf", 0, winreg.REG_SZ, subprocess.list2cmdline(_background_command()))
        elif turn is False:
            with contextlib.suppress(FileNotFoundError):
                winreg.DeleteValue(k, "TheLastShelf")
        try:
            return bool(winreg.QueryValueEx(k, "TheLastShelf")[0])
        except FileNotFoundError:
            return False


def open_in_background():
    """Another copy of the program, without a window. If this one is open, the other waits until it closes."""
    import subprocess
    # PYINSTALLER_RESET_ENVIRONMENT: the copy of the .exe uses its own temporary folder and not this one's
    subprocess.Popen(_background_command() + ["--detached"], cwd=HOME, env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=subprocess.CREATE_NO_WINDOW)


def quit_app():
    _write_address("")
    threading.Timer(0.5, PROCESS["srv"].shutdown).start()  # gives time to answer the page


# ------------------------------------------------------------------------------------------- updates
REPO = (os.environ.get("LASTSHELF_REPO") or "https://git.thelastshelf.org/thelastshelf/lastshelf").rstrip("/")
_UPDATE = {"t": 0, "data": None, "lock": threading.Lock(), "installing": False}


def _version_key(v):
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(v or "").strip())
    return tuple(map(int, m.groups())) if m else None


def _get(url, limit, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "LastShelf/" + VERSION})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise RuntimeError("the update is bigger than expected")
    return data


def _can_install():
    """Only LastShelf.exe, opened on your own computer, can replace itself. Elsewhere we just say where to get it."""
    return bool(getattr(sys, "frozen", False)) and sys.platform == "win32" and PROCESS["local"]


def _how_to_update():
    """How this copy gets a new version when it cannot replace itself."""
    if os.path.exists("/.dockerenv") or os.path.exists("/run/.containerenv"):
        return "docker"
    if getattr(sys, "frozen", False):
        return "exe"  # opened for other devices: from there it is not replaced
    return "git" if os.path.exists(os.path.join(HERE, ".git")) else "source"


def check_update(force=False, timeout=30):
    """Is there a newer release? Asked to our own repository, at most every 12 hours."""
    if not force and not config().get("check_updates", True):
        return {"current": VERSION, "off": True}
    with _UPDATE["lock"]:
        if force or not _UPDATE["data"] or time.time() - _UPDATE["t"] > 12 * 3600:
            host, _, path = REPO.partition("://")[2].partition("/")
            api = f"{REPO.partition('://')[0]}://{host}/api/v1/repos/{path}/releases/latest"
            _UPDATE["data"] = json.loads(_get(api, 2 * 1024 ** 2, timeout))
            _UPDATE["t"] = time.time()
        rel = _UPDATE["data"]
    latest = _version_key(rel.get("tag_name"))
    newer = bool(latest and latest > _version_key(VERSION))
    return {"current": VERSION, "latest": ".".join(map(str, latest)) if latest else None, "newer": newer,
            "can_install": newer and _can_install(), "how": _how_to_update(), "page": REPO + "/releases/latest"}


def _app_update():
    """The file with only the app of the latest release, if it is made for the Python and libraries that this
    LastShelf.exe carries. If not, the whole exe has to be replaced."""
    name = f"LastShelf-app-{RUNTIME}.zip"
    return name if RUNTIME and any(a.get("name") == name for a in _UPDATE["data"].get("assets") or ()) else None


def _download_release(name, timeout=120):
    import hashlib
    url = f"{REPO}/releases/download/{_UPDATE['data']['tag_name']}/{name}"
    expected = _get(url + ".sha256", 4096, min(timeout, 30)).decode("ascii", "replace").split()[:1]
    data = _get(url, 200 * 1024 ** 2, timeout)
    if not expected or hashlib.sha256(data).hexdigest() != expected[0].lower():
        raise RuntimeError("The download does not match its published SHA-256. Nothing was changed.")
    return data


def _install_app(name, version, timeout=120):
    """Puts the new app in its own folder. windows/start.py opens it the next time, and if it fails it goes back."""
    data = _download_release(name, timeout)
    folder = os.path.join(sys.lastshelf_updates, version)
    tmp = f"{folder}.{os.getpid()}.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = json.loads(z.read("app.json"))
            if info["version"] != version or info["runtime"] != RUNTIME or "lastshelf.py" not in info["files"]:
                raise RuntimeError("The update is for another version. Nothing was changed.")
            for n in ["app.json", *info["files"]]:
                if os.path.basename(n) != n or n in ("", ".", ".."):
                    raise RuntimeError("The update has an unexpected file. Nothing was changed.")
                with open(os.path.join(tmp, n), "wb") as fh:
                    fh.write(z.read(n))
                    fh.flush()
                    os.fsync(fh.fileno())
        if os.path.isdir(folder):  # a previous attempt that did not open, or another LastShelf.exe already put it
            shutil.rmtree(folder + ".old", ignore_errors=True)
            try:
                os.rename(folder, folder + ".old")
            except PermissionError:
                return  # it is open right now, so it works
        os.rename(tmp, folder)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _newest_first():
    """LastShelf.exe seldom changes, so the one you just downloaded may carry an older app. The first time it is opened,
    if there is a newer one, get it before opening. True = this copy has to close, the updated one is opening."""
    import subprocess
    if not RUNTIME or not getattr(sys, "lastshelf_built_in", False):
        return False
    mark = os.path.join(sys.lastshelf_folder, "opened")
    if os.path.exists(mark):
        return False
    try:
        open(mark, "w").close()  # before trying: whatever happens, only once
        info = check_update(timeout=6)
        name = info.get("newer") and _app_update()
        if not name:
            return False
        _install_app(name, info["latest"], 20)
        subprocess.Popen([sys.executable] + sys.argv[1:], cwd=os.getcwd())
        return True
    except Exception as e:  # noqa: BLE001 (no network, for example: open what there is)
        print(f"Update: {e}")
        return False


def install_update():
    """Download the new version, compare it with its published SHA-256 and open it. If only the app changed, the exe
    stays as it is. If not, the new LastShelf.exe takes the place of this one, which is kept until the new one starts.
    Your data folder is not touched."""
    import subprocess
    if not _can_install():
        raise RuntimeError("Only LastShelf.exe can update itself. Get the new version from " + REPO + "/releases/latest")
    with _UPDATE["lock"]:
        if _UPDATE["installing"]:
            raise RuntimeError("It is already updating.")
        _UPDATE["installing"] = True
    exe = sys.executable
    new, old = exe + ".new", exe + ".old"
    try:
        info = check_update(force=True)
        if not info["newer"]:
            raise RuntimeError("You already have the latest version.")
        app = _app_update()
        if app:
            _install_app(app, info["latest"])
            subprocess.Popen(_background_command() + ["--detached"] if PROCESS["fondo"] else
                             [exe, "--port", str(PROCESS["puerto"]), "--no-browser", "--updated"], cwd=HOME)
            quit_app()
            return {"ok": True, "version": info["latest"]}
        data = _download_release("LastShelf.exe")
        if data[:2] != b"MZ":
            raise RuntimeError("The download is not a Windows program. Nothing was changed.")
        with open(new, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        with contextlib.suppress(FileNotFoundError):
            os.remove(old)
        os.rename(exe, old)  # Windows lets a running program be renamed, not overwritten
        try:
            os.rename(new, exe)
            # PYINSTALLER_RESET_ENVIRONMENT: the new copy must unpack itself, not reuse this one's files
            env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
            if PROCESS["fondo"]:
                subprocess.Popen(_background_command() + ["--detached"], cwd=HOME, env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                subprocess.Popen([exe, "--port", str(PROCESS["puerto"]), "--no-browser", "--updated"], cwd=HOME, env=env,
                                 creationflags=subprocess.CREATE_NEW_CONSOLE)
        except OSError:
            if os.path.exists(exe):
                os.replace(exe, new)
            os.rename(old, exe)
            raise
    except BaseException:
        _UPDATE["installing"] = False
        with contextlib.suppress(OSError):
            os.remove(new)
        raise
    quit_app()
    return {"ok": True, "version": info["latest"]}


def _remove_old_exe():
    """After an update: the previous .exe, once it has closed."""
    old = sys.executable + ".old"
    for _ in range(30):
        if not getattr(sys, "frozen", False) or not os.path.exists(old):
            return
        with contextlib.suppress(OSError):
            os.remove(old)
        time.sleep(2)


def _already_open(port):
    """Is there a copy already answering? In Windows two programs can open the same port without an error."""
    with contextlib.suppress(OSError), socket.create_connection(("127.0.0.1", port), 1):
        return True
    return False


def _who_answers(port, host="127.0.0.1"):
    """Who has that port: "ours" (Last Shelf), "locked" (Last Shelf, and it has the lock of its data folder), "other" (another
    program), "quiet" (it accepts and says nothing: ours while it is busy or closing), "cut" (it hung up: ours when it ends)
    or "free"."""
    try:
        ours = lambda r: "locked" if r.headers.get("Last-Shelf-Lock") else "ours"
        with urllib.request.urlopen(f"http://{host}:{port}/api/tarea", timeout=5) as r:
            return ours(r) if "activa" in json.loads(r.read(100_000)) else "other"
    except urllib.error.HTTPError as e:
        return ours(e) if "The Last Shelf" in (e.headers.get("WWW-Authenticate") or "") else "other"
    except (OSError, ValueError, TypeError, http.client.HTTPException) as e:
        why = getattr(e, "reason", e)
        return "free" if isinstance(why, ConnectionRefusedError) else "quiet" if isinstance(why, TimeoutError) \
            else "cut" if isinstance(why, ConnectionError) else "other"


class Server(ThreadingHTTPServer):
    """One copy for each port. On Windows, "reuse the address" would let a second one in while the first still closes, and
    both would write the same data."""
    allow_reuse_address = os.name != "nt"


def _lock_data():
    """Only one copy for each data folder: two would write the same files, and one would lose its downloads. The system
    lets go of the lock by itself if the program ends in any way. "mine", "taken" or "none" (that folder knows no locks:
    some network drives)."""
    try:
        fh = open(data_path(LOCK), "a+", encoding="utf-8")
    except OSError:
        return "none"
    try:
        if os.name == "nt":
            import msvcrt
            fh.seek(1 << 30)  # far from the text: on Windows nobody can read what is locked
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as e:
        fh.close()
        return "taken" if isinstance(e, PermissionError if os.name == "nt" else BlockingIOError) else "none"
    PROCESS["lock"] = fh
    _write_address("")
    return "mine"


def _write_address(address):
    """In the file of the lock: where the page of this copy is, or nothing if it is starting or closing."""
    fh = PROCESS["lock"]
    if fh:
        with contextlib.suppress(OSError, ValueError):
            fh.seek(0)
            fh.truncate()
            fh.write(address)
            fh.flush()


def _take_data(wait):
    """Waits until this copy has the data folder for itself. Returns None, or the address of the copy that has it and
    answers. "wait" is, as in _listen, for the one that is closing after an update."""
    begin, told = time.time(), False
    while _lock_data() == "taken":
        address, passed = "", time.time() - begin
        with contextlib.suppress(OSError, ValueError), open(data_path(LOCK), encoding="utf-8") as fh:
            address = fh.read(300).strip()
        found = re.fullmatch(r"http://(\S+):(\d+)/", address)
        if found and passed >= wait and _who_answers(int(found[2]), found[1]) in ("ours", "locked"):
            return address
        if passed > 3 and not told:
            told = True
            print("Another copy of Last Shelf has this data folder: waiting for it to close.")
        if passed > CLOSING:
            raise SystemExit(f"Another copy of Last Shelf has the folder {DATA} and does not answer. Close it and open Last Shelf again.")
        time.sleep(0.5)
    return None


LOCK = "running.lock"
CLOSING = 600  # seconds that a copy that has the data folder and does not answer can take to close
PATIENCE = 90  # seconds that a copy that does not answer has to finish closing


def _listen(host, port, wait):
    """The server of the page, in the first port that can be had: (server, port). (None, port) only if a Last Shelf that is
    open has just answered there. "wait" is for the copy that is closing after an update: it can still answer."""
    begin, cuts, last = time.time(), 0, port + 20
    while True:
        error, who = None, _who_answers(port) if _already_open(port) else "free"
        if who == "locked":  # we have the lock of our folder, so that one works with another folder
            who = "other" if PROCESS["lock"] else "ours"
        if who == "free":
            try:
                return Server((host, port), Local), port
            except OSError as e:
                error = e
        passed = time.time() - begin
        cuts = cuts + 1 if who == "cut" else 0
        if who == "ours" and passed >= wait:
            return None, port
        # the port is reserved by Windows, or the one that has it does not let go
        refused = isinstance(error, PermissionError) and passed > 5 or error and error.errno == errno.EADDRNOTAVAIL
        if who == "other" or cuts > 3 or refused or passed > max(wait, PATIENCE):
            if port >= min(last, 65535) or host != "127.0.0.1":  # one that others reach cannot change by itself
                raise SystemExit(f"Last Shelf cannot open the port {port}: {error or 'another program uses it'}. Choose another one with --port.")
            print(f"The port {port} is not free: trying {port + 1}.")
            port, begin, cuts = port + 1, time.time(), 0
            continue
        time.sleep(0.5)


def run(port=8765, open_browser=True, host="127.0.0.1", background=False, updated=False, begin=None):
    """begin: what works with the data on its own. It starts when no other copy has them."""
    core.utf8_output()
    os.makedirs(DATA, exist_ok=True)
    if host not in ("127.0.0.1", "localhost", "::1") and not ACCESS["clave"]:
        sys.exit("Para abrir Last Shelf a otras máquinas pon usuario y contraseña (--usuario/--clave o "
                 "LASTSHELF_USUARIO/LASTSHELF_CLAVE): cualquiera podría manejar tu qBittorrent.")
    wait = 90 if updated else 40 if background else 0
    url, srv = _take_data(wait), None
    if not url:
        srv, port = _listen(host, port, wait)
        url = f"http://127.0.0.1:{port}/"
    if srv is None:  # it is already open (double click again): only open the browser
        print(f"Last Shelf was already open at {url}")
        if open_browser:
            webbrowser.open(url)
        return
    srv.daemon_threads = True
    PROCESS.update(srv=srv, puerto=port, fondo=background, local=host in ("127.0.0.1", "localhost", "::1"))
    if begin:
        begin()
    # with 0.0.0.0 it is also in 127.0.0.1; with the address of one network card, only there
    _write_address(url if host in ("127.0.0.1", "localhost", "0.0.0.0", "", "::") else f"http://{f'[{host}]' if ':' in host else host}:{port}/")
    if os.path.exists(os.path.join(data_path("piezas"), "piezas.json")):
        # there were books by pieces: go on downloading and sharing them
        try:
            engine()
        except Exception as e:  # noqa: BLE001
            print(f"Motor de piezas: {e}")
    def warm_up():
        _no_error(method)  # already known when the page opens
        _no_error(mine)  # keep sharing your folders, if it is on
    # not before the server is listening: on Windows, loading libtorrent while another thread opens its first socket
    # can leave both waiting for each other forever
    threading.Thread(target=warm_up, daemon=True).start()
    threading.Thread(target=_remove_old_exe, daemon=True).start()
    closed = threading.Event()
    icon = _tray(url, closed, open_browser or updated)
    print(f"Abierto en {url}  (cierra esta ventana para salir)")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    with contextlib.suppress(KeyboardInterrupt):
        srv.serve_forever()
    _write_address("")  # whoever opens it now waits until this one ends
    TASK.stop.set()  # whatever is under way stops waiting
    if _ENGINE["m"]:
        _ENGINE["m"].close()
    if _MINE["m"]:
        _MINE["m"].close()
    closed.set()
    if icon:
        icon.close()


def _tray(url, closed, notice):
    """LastShelf.exe has no window: an icon next to the clock opens the page and closes the app. The notice that says
    so is shown only once."""
    if not RUNTIME:
        return None
    try:
        import tray
        notice = notice and not read_json("tray.json", {}).get("notice")
        icon = tray.Tray(lambda: webbrowser.open(url), quit_app, closed, notice)
        if notice:
            save_json("tray.json", {"notice": True})
        return icon
    except Exception as e:  # noqa: BLE001 (the app works the same without the icon)
        print(f"Tray: {e}")
        return None


def main():
    ap = argparse.ArgumentParser(description="The Last Shelf (proyecto independiente): elige y baja solo lo que quieres de los torrents públicos de libros")
    ap.add_argument("--port", "--puerto", dest="port", type=int, default=8765)
    ap.add_argument("--no-browser", "--no-abrir", dest="no_browser", action="store_true")
    ap.add_argument("--background", "--fondo", dest="background", action="store_true", help="Windows: sin ventana ni navegador")
    ap.add_argument("--detached", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--updated", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--host", default=os.environ.get("LASTSHELF_HOST", "127.0.0.1"),
                    help="0.0.0.0 para usarlo desde otras máquinas (pide usuario y clave)")
    ap.add_argument("--user", "--usuario", dest="user", default=None)
    ap.add_argument("--password", "--clave", dest="key", default=None)
    a = ap.parse_args()
    if a.key is not None:
        ACCESS["usuario"], ACCESS["clave"] = a.user or "lastshelf", a.key
    if RUNTIME:
        a.detached = a.detached or a.background  # there is no window to get rid of
        if _newest_first():
            return
    if a.background and not a.detached and sys.platform == "win32":
        PROCESS["puerto"] = a.port
        return open_in_background()
    migrate_data()

    def begin():
        threading.Thread(target=_beats, daemon=True).start()
        threading.Thread(target=_follow_mine, daemon=True).start()
        threading.Thread(target=_follow_calibre, daemon=True).start()
        threading.Thread(target=PLANS.follow, args=(TASK,), daemon=True).start()
        threading.Timer(1, lambda: _no_error(book_list)).start()  # My Books ready before you get there
    run(a.port, not (a.no_browser or a.background), a.host, a.detached, a.updated, begin)


def _from_engine():
    """What you share with our own engine: [(btih, books, bytes)]. With qBittorrent as the method, packages and blocks are
    not added: it is counted as always."""
    m = _ENGINE["m"]
    own = [(x["btih"], x["books"], x["shared"]) for x in (_MINE["m"].status() if _MINE["m"] else ()) if x["shared"]]
    return (m.totals(only_loose=method() == "qbittorrent") if m else []) + own


def _how_much_we_share():
    qb, ours = qbit_to_read(), _from_engine()
    if qb is None:
        return {"books": sum(x[1] for x in ours), "bytes": sum(x[2] for x in ours), "torrents": len(ours)}
    ts, books = qb_torrents(qb) + _outside_to_count(qb), 0
    for t in ts:
        with contextlib.suppress(Exception):
            books += qb_whole(qb, t)["ready"] if t["_whole"] else sum(1 for f in qb_files(qb, t) if f.get("priority", 0) > 0 and f.get("progress", 0) >= 1)
    save_qb_cache()
    return {"books": books + sum(x[1] for x in ours), "torrents": len(ts) + len(ours),
            "bytes": sum(int(t.get("completed") or 0) for t in ts) + sum(x[2] for x in ours)}


def _send_verified(inst):
    """Anonymous (id of the installation, not your nickname): "these files are whole". Only the new ones."""
    added = sorted(set(_MY.get("verificados") or ()) - set(read_json("verificados_enviados.json", [])))
    for i in range(0, len(added), 2000):
        ask_server("/api/c/verify", {"instalacion": inst, "md5s": added[i:i + 2000]}, timeout=30)
        save_json("verificados_enviados.json", sorted(set(read_json("verificados_enviados.json", [])) | set(added[i:i + 2000])))


def _no_error(f, *a):
    try:
        return f(*a)
    except Exception:  # noqa: BLE001 (in the background: it must never break anything)
        return None


def upload_cover(md5):
    """If the catalog has no cover for a book you have, sends it the one in the file itself. Only the image and the md5,
    nothing about you. Only if you turned on share_stats."""
    import base64
    md5 = (md5 or "").lower()
    local_path = (_MY.get("con_tapa") or {}).get(md5)
    if not local_path or not config().get("estadisticas_anonimas", False):
        return None
    r = cover_in_file(local_path)
    if not r or len(r[0]) > 6_000_000:
        return None
    res = ask_server("/api/cover-upload", {"md5": md5, "imagen": base64.b64encode(r[0]).decode()}, timeout=60).get("resultado")
    cache = os.path.join(data_path("portadas"), "md5_" + md5)
    if res == "guardada" and os.path.exists(cache) and not os.path.getsize(cache):
        os.remove(cache)  # next time it is asked for again to the server, which has it by then
    return res


_OFFERING = threading.BoundedSemaphore(4)


def _offer_cover(md5):
    """upload_cover() in the background, a few at once: each one holds its image until the catalog answers, and a page can
    ask for a hundred. The ones left out go in the next round of _send_covers()."""
    if not _OFFERING.acquire(blocking=False):
        return

    def work():
        try:
            _no_error(upload_cover, md5)
        finally:
            _OFFERING.release()
    threading.Thread(target=work, daemon=True).start()


def _send_covers():
    """Little by little (40 per round): covers that the catalog does not have, taken from your books."""
    done = set(read_json("portadas_enviadas.json", []))
    unfinished = [m for m in (_MY.get("con_tapa") or {}) if m not in done][:40]
    for m in unfinished:
        if server_cover(m) is None:  # the server does not have it (and already looked for it on the internet)
            try:
                upload_cover(m)
            except RuntimeError:
                break
        done.add(m)
    if unfinished:
        save_json("portadas_enviadas.json", sorted(done))


def _guardian_beat():
    """Only if you have a nickname and turned on being in the ranking: which torrents you share (infohash and bytes)."""
    if not _community_token() or not community("/api/c/me").get("ranking"):
        return
    qb = qbit_to_read()
    ts = [{"hash": h, "completed": n} for h, _, n in _from_engine()] + (qb_torrents(qb) + _outside_to_count(qb) if qb else [])
    # of a whole torrent, the finished files that are on this computer: its pieces are already checked
    books = len(_MY.get("verificados") or ()) + sum(x["_books"] for x in _MY.get("whole") or ()
                                                     if x["_books"] and os.path.exists(x["_root"] or x["_base"]))
    community("/api/c/guardian", {"torrents": [[t["hash"], int(t.get("completed") or 0)] for t in ts], "books": books})


def _beats():
    """An anonymous beat, so that the project knows how many people share and how much. Only if you turned it on (share_stats)."""
    import secrets
    time.sleep(120)
    while True:
        try:
            if config().get("estadisticas_anonimas", False):
                inst = read_json("instalacion.json", {}) or {}
                if not inst.get("id"):
                    inst = {"id": secrets.token_hex(16)}
                    save_json("instalacion.json", inst)
                # each notice on its own: if one fails, the others are sent anyway
                _no_error(lambda: _confirm_outside(qbit_to_read()))
                _no_error(lambda: ask_server("/api/heartbeat", dict(_how_much_we_share(), id=inst["id"], version=VERSION), timeout=30))
                _send_verified(inst["id"])
                _send_covers()
                _no_error(_report_blocks, inst["id"])
                _no_error(_report_pieces, inst["id"])
            _no_error(_finish_blocks)
            if config().get("nombres_legibles", True):
                _no_error(rename_engine_files, _log_engine)  # the ones left without a name because there was no connection
        except Exception:  # noqa: BLE001  without qBittorrent or network: it is tried again next time
            pass
        with contextlib.suppress(Exception):
            _guardian_beat()
        time.sleep(1800)


if __name__ == "__main__":
    main()
