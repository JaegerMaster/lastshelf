# SPDX-License-Identifier: AGPL-3.0-or-later
"""
motor_piezas.py - Our own engine: downloads and shares without needing qBittorrent.

It does three things (one torrent can have all three):
  - loose files of a torrent, or the whole torrent, straight to your download folder;
  - donated blocks: a stretch of bytes of a torrent;
  - books that live INSIDE .tar/.zip packages.

For these last ones, instead of downloading the whole package (hundreds of GB), it asks only for the pieces of the
torrent that cover the book, takes the book out, checks its md5 and leaves it in your folder. Those pieces stay and are
still shared (seeded) while the program is open.

It uses libtorrent (pip install libtorrent). Its state is kept in data/pieces/.
"""
import contextlib
import hashlib
import json
import os
import re
import shutil
import struct
import threading
import time
import unicodedata
import zlib

from lastshelf_nucleo import file_ext, torrent_id

try:
    import libtorrent as lt
except ImportError:  # the rest of the program works without it
    lt = None

PRIO = 7  # high priority for the pieces we do want
NORMAL = 4  # loose files and whole torrents
CHUNK = 1 << 20  # what is held in memory of a book while it is read, taken out or checked
EXTRAS_WAIT = 120  # seconds between two questions about the extra books of the same torrent
# what is saved of each torrent besides its package books and its blocks (these names are the ones in piezas.json):
#   carpeta   where its files go (if missing, it is a job by pieces and lives in data/pieces/paquetes)
#   destino   the download folder asked for; pedido: keys not yet looked up in the list of files
#   archivos  {index: {"clave" (key), "nombre" (name), "tam" (size), "estado": bajando|listo|borrado, "extra"}}
#   todo      the whole torrent is wanted; donado: it is lent space; completo: we already have all of it
SAVED_KEYS = ("carpeta", "destino", "pedido", "archivos", "todo", "donado", "completo", "raiz", "pieces_root",
              "anotar", "propios", "propio_parts")  # what was not on the disk before the app: see _note
CHECKING = (lt.torrent_status.checking_files, lt.torrent_status.checking_resume_data) if lt else ()
SETTLE = 60  # seconds that a busy disk has to write the end of a file before it is called wrong
REASONS = {112: "no queda espacio en el disco", 28: "no queda espacio en el disco", 39: "no queda espacio en el disco",
           5: "no tengo permiso para escribir en esa carpeta", 13: "no tengo permiso para escribir en esa carpeta",
           2: "falta un archivo o la carpeta", 3: "falta un archivo o la carpeta",
           21: "el disco no está listo", 19: "el disco está protegido contra escritura"}


def available():
    return lt is not None


def md5_of(path):
    m = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            m.update(chunk)
    return m.hexdigest()


def _inside(path, folder):
    """Is that file really inside the folder, also after following links?"""
    if os.path.islink(path):
        return False
    path, folder = (os.path.normcase(os.path.realpath(x)) for x in (path, folder))
    return path.startswith(folder.rstrip("\\/") + os.sep)


def _taken(target, path):
    """Is there already another file with that name? Renaming would write over it."""
    try:
        return os.path.lexists(target) and not os.path.samefile(target, path)
    except OSError:
        return True


def _plain(name):
    """To compare names as the disk does: many do not tell capitals apart, and macOS can write the accents in another way."""
    return unicodedata.normalize("NFC", name).lower()


def inflate(chunks):
    """The content of a zip member, bit by bit. One that grows far more than any book does is a trap: the disk would
    be filled with it before its md5 can say so."""
    z, read, out = zlib.decompressobj(-15), 0, 0
    for data in chunks:
        read += len(data)
        while data and not z.eof:
            piece = z.decompress(data, CHUNK)
            data = z.unconsumed_tail
            out += len(piece)
            if out > 64 * CHUNK and out > 200 * read:
                raise ValueError("the file inside the zip grows too much")
            yield piece
        if z.eof:
            return
    yield z.flush()


class _Layout:
    """(start, size, name) of each file of a torrent (name None = padding), read from libtorrent when it is asked for."""
    def __init__(self, ti):
        self.ti, self.fs = ti, ti.orig_files() if hasattr(ti, "orig_files") else ti.files()
        self.padding = self.fs.flag_pad_file

    def __len__(self):
        return self.fs.num_files()

    def __getitem__(self, i):
        fs = self.fs
        if not 0 <= i < fs.num_files():
            raise IndexError(i)
        return (fs.file_offset(i), fs.file_size(i),
                None if fs.file_flags(i) & self.padding else fs.file_path(i).replace("\\", "/"))


class Engine:
    def __init__(self, data_dir, books_folder, port=6891, name_for=None, log=print, neighbors=None,
                 key_of=None, want_extra=None, on_finished=None, pieces_root=None):
        if lt is None:
            raise RuntimeError("Falta libtorrent: instala con «pip install libtorrent».")
        self.dir = data_dir
        self.packages_dir = os.path.join(data_dir, "paquetes")
        self.resume_dir = os.path.join(data_dir, "resume")
        self.folder = books_folder
        self.name_for = name_for or (lambda book: f"{book['md5']}.{file_ext(book.get('extension'))}")
        self.log = log
        # neighbors(path, ranges) -> books that fit whole in those bytes ("extras"); None = do not look
        self.neighbors = neighbors
        # key_of(name) -> the md5/aacid in the name; want_extra(key) -> keep the ones that come along for free;
        # on_finished() -> called when loose files are complete (to give them a readable name)
        self.key_of = key_of or (lambda name: None)
        self.want_extra = want_extra or (lambda key: False)
        self.on_finished = on_finished or (lambda: None)
        # pieces_root() -> folder for the pieces of new packages; "" = next to the app's data (as always)
        self.pieces_root = pieces_root or (lambda: "")
        self.layouts = {}  # btih -> [(start, size, name)] of each file (name None = padding)
        self.counts = {}  # btih -> (number of pieces, when, [files, complete ones, complete ones with an id]) of whole torrents
        self.seen = {}  # btih -> number of pieces the last time its files were looked at
        self.faults = {}  # btih -> {"motivo" (reason), "t"}: the disk cannot be written or read
        self.disk_reasons = {}  # btih -> the last reason libtorrent gave
        self.waits = {}  # btih -> rounds waiting for libtorrent to apply the priorities
        self.recheck = set()  # btih to check again (a deleted file was asked for again)
        self.not_found = set()  # btih asked for whose book was not in the torrent
        self.finished = set()  # btih that had everything when something more was asked for
        self.readd = set()  # btih to add again
        self.noted = False  # there are notes of what is ours to write down before anything is downloaded
        self.to_save = set()  # btih whose state has to be written down now
        self.dirty, self.last_save, self.hurry = False, 0, False
        self.extras_checked = {}  # btih -> number of pieces we had the last time
        self.extras_next = {}  # btih -> (when we can ask the server again, failures in a row)
        # the books folder is created when it is used: it can be a drive that is not connected
        for d in (self.packages_dir, self.resume_dir):
            os.makedirs(d, exist_ok=True)
        self.lock = threading.RLock()
        self.retry_at = {}  # (btih, md5) -> when to try again to take that book out of its package
        self.jobs = {}  # btih -> {"ruta" (path), "magnet", "libros": {md5: book}}
        self.handles = {}
        self.applied = set()
        self.ses = lt.session({
            "listen_interfaces": f"0.0.0.0:{port},[::]:{port}",
            "enable_dht": True, "enable_lsd": True, "enable_upnp": True, "enable_natpmp": True,
            "alert_mask": lt.alert.category_t.error_notification | lt.alert.category_t.status_notification
                          | lt.alert.category_t.storage_notification,
            # with many torrents they take turns (only the ones that go to your folder; the rest do not use turns)
            "active_downloads": 40, "active_seeds": 1000, "active_limit": 1200, "alert_queue_size": 20000,
            "user_agent": "Last Shelf/1.0 libtorrent/" + lt.__version__,
        })
        self._load()
        self.alive = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    # ------------------------------------------------------------------ state on disk
    def _state_path(self):
        return os.path.join(self.dir, "piezas.json")

    def _save(self):
        with self.lock:  # until it is written: the engine and a request of yours can save at the same time
            data = {h: {"ruta": t["ruta"], "magnet": t["magnet"], "libros": list(t["libros"].values()),
                        "rangos": t.get("rangos") or {}, **{k: t[k] for k in SAVED_KEYS if t.get(k)}}
                    for h, t in self.jobs.items()}
            tmp = self._state_path() + ".tmp"
            self.dirty = True  # in case it cannot be written
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(data, ensure_ascii=False))
            os.replace(tmp, self._state_path())
            self.dirty = False
            self.last_save = time.time()

    def _load(self):
        try:
            with open(self._state_path(), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            data = {}
        for h, t in data.items():
            if torrent_id(h, t.get("magnet")) != h:
                self.log(f"motor de piezas: not a torrent, skipped: {h[:60]!r}")
                continue
            for x in t["libros"]:  # up to 1.4.0 the scihub ones missed their last byte: do them again
                if x.get("tipo") == "zip" and x.get("fin") and x["fin"] - x["inicio"] == (x.get("tam") or 0) - 1:
                    x["fin"] += 1
                    if x.get("estado") == "error":
                        x["estado"], x["intentos"] = "esperando", 0
                        x.pop("error", None)
            for a in (t.get("archivos") or {}).values():  # clocks of the last time it was open
                a.pop("_t", None)
                a.pop("_n", None)
            self.jobs[h] = {"ruta": t["ruta"], "magnet": t["magnet"], "libros": {x["md5"]: x for x in t["libros"]},
                                "rangos": t.get("rangos") or {}, **{k: t[k] for k in SAVED_KEYS if t.get(k)}}
            try:
                self._add_handle(h)
            except Exception as e:  # noqa: BLE001 - a bad one does not stop the others from starting
                self.log(f"motor de piezas: {e}")

    # ------------------------------------------------------------------ torrents
    def _base(self, h):
        """The folder where libtorrent keeps the files of that torrent."""
        t = self.jobs[h]
        return t.get("carpeta") or os.path.join(t.get("pieces_root") or self.packages_dir, h)

    def _choose_root(self, t):
        """A new package: decide where its pieces live. It is remembered, so changing the folder later
        does not lose what was already downloaded."""
        root = self.pieces_root()
        if root:
            t["pieces_root"] = root

    def _folder_missing(self, h):
        """True if its folder is not there (an external drive that is not connected, say): touch nothing until it is back."""
        t = self.jobs[h]
        if not t.get("carpeta"):
            root = t.get("pieces_root")
            if not root or os.path.isdir(root):
                return False
            if os.path.exists(os.path.join(self.resume_dir, h + ".fastresume")):
                return True  # it was there before: the drive is not connected
            try:
                os.makedirs(root, exist_ok=True)
            except OSError:
                return True
            return False
        if os.path.isdir(t["carpeta"]):
            return False
        if t.get("completo") or any(a["estado"] == "listo" for a in (t.get("archivos") or {}).values()):
            return True
        try:
            os.makedirs(t["carpeta"], exist_ok=True)
        except OSError:
            return True
        return False

    def _mark_deleted(self, h):
        """Complete files that you deleted by hand: they are not downloaded again by themselves. If they show up again, they
        are taken back."""
        n = 0
        for a in (self.jobs[h].get("archivos") or {}).values():
            there = os.path.exists(self.path_of(h, a)) or bool(a.get("nuevo")) and os.path.exists(os.path.join(self._base(h), a["nuevo"]))
            if a["estado"] == "listo" and not there:
                a["estado"] = "borrado"
                n += 1
            elif a["estado"] == "borrado" and there:
                a["estado"], a["propio"] = "bajando", False  # you put it there
                self.recheck.add(h)
                n += 1
        self.dirty |= bool(n)
        return n

    def _add_handle(self, h):
        t = self.jobs[h]
        folder, atp = t.get("carpeta"), None
        with contextlib.suppress(Exception):  # there is none, or it is damaged
            with open(os.path.join(self.resume_dir, h + ".fastresume"), "rb") as fh:
                atp = lt.read_resume_data(fh.read())
        if folder:
            if self._folder_missing(h):
                self._fault(h, "falta un archivo o la carpeta")
                return
            if t.get("todo") and t.get("completo") and t.get("raiz") and not t.get("archivos") \
                    and not os.path.exists(os.path.join(folder, t["raiz"])):
                self.log(f"{self._short(h)}: borraste su carpeta, así que dejo de compartirlo.")
                del self.jobs[h]
                self.dirty = True
                return
            self._find_renamed(h, dict(atp.renamed_files) if atp else {})
            self._mark_deleted(h)
        elif self._folder_missing(h):
            self._fault(h, "falta un archivo o la carpeta")
            return
        if atp is None:
            atp = lt.parse_magnet_uri(t["magnet"])
            # "upload only" until we have the metadata and have marked the pieces we want
            atp.flags |= lt.torrent_flags.upload_mode
        if not atp.peers:
            atp.peers = lt.parse_magnet_uri(t["magnet"]).peers  # the ones that the link itself brings
        atp.save_path = self._base(h)
        atp.flags &= ~lt.torrent_flags.paused
        if folder:
            if t.get("archivos"):  # its state can be lost, or older than the names
                atp.renamed_files = {**dict(atp.renamed_files), **{int(i): a["nombre"] for i, a in t["archivos"].items()}}
            atp.flags |= lt.torrent_flags.auto_managed | lt.torrent_flags.upload_mode  # _apply lifts it
            deleted = [int(i) for i, a in (t.get("archivos") or {}).items() if a["estado"] == "borrado"]
            if deleted and len(atp.file_priorities) > max(deleted):
                fp = list(atp.file_priorities)
                for i in deleted:
                    fp[i] = 0
                atp.file_priorities = fp
        else:
            atp.flags &= ~lt.torrent_flags.auto_managed
        self.handles[h] = self.ses.add_torrent(atp)

    @staticmethod
    def _id(path, btih, magnet):
        """The id names a folder: only a real one, and the same as in the magnet."""
        h = torrent_id(btih, magnet or "")
        if not h:
            raise RuntimeError(f"The server sent a torrent with a wrong id: {str(path)[:120]}")
        return h

    def add(self, torrent):
        """torrent: {"ruta","btih","magnet","libros":[{md5,inicio,fin,cab,archivo,tipo,tam,titulo,autor,extension}]}, as the
        server sends it."""
        h = self._id(torrent.get("ruta"), torrent.get("btih"), torrent.get("magnet"))
        with self.lock:
            new = h not in self.jobs
            t = self.jobs.setdefault(h, {"ruta": torrent["ruta"], "magnet": torrent["magnet"], "libros": {}})
            n = 0
            for book in torrent["libros"]:
                known = t["libros"].get(book["md5"])
                if known:
                    known.pop("regalo", None)  # it came along for free and now it is asked for: it is one of yours
                if not known or known["estado"] in ("error", "borrado"):  # new, it failed or it was removed: get it
                    t["libros"][book["md5"]] = {**book, "estado": "esperando"}
                    n += 1
            if new:
                self._choose_root(t)
                self._add_handle(h)
            self._wants_more(h)
        self._save()
        return n

    def _wants_more(self, h):
        """Something more of a torrent was asked for: work out again which pieces to download."""
        hd = self.handles.get(h)
        if hd and hd.is_valid() and hd.status().is_finished and hd.status().has_metadata:
            self.finished.add(h)
        self.applied.discard(h)

    def _add_loose(self, path, btih, magnet, folder):
        """Adds (or gets back) a torrent whose files go to a folder of yours. Call it with the lock held."""
        h = self._id(path, btih, magnet)
        new = h not in self.jobs
        # if we already had it as a block or package, it stays where it is and its files are copied when done
        t = self.jobs.setdefault(h, {"ruta": path, "magnet": magnet, "libros": {}, "carpeta": folder})
        t["destino"] = folder
        if new:
            t["anotar"] = True
        return h, t, new

    def add_files(self, path, btih, magnet, keys, names, folder):
        """Downloads only the files of the torrent that have one of those keys (md5 or aacid) in their name, or that are
        called that. Which ones they are is known when the list of files arrives."""
        with self.lock:
            h, t, new = self._add_loose(path, btih, magnet, folder)
            p = t.get("pedido") or {"claves": [], "nombres": []}
            t["pedido"] = {"claves": sorted(set(p["claves"]) | set(keys or [])),
                           "nombres": sorted(set(p["nombres"]) | set(names or []))}
            self.not_found.discard(h)
            if new:
                self._add_handle(h)
            self._wants_more(h)
        self._save()
        return new

    def add_whole(self, path, btih, magnet, folder, donated=False):
        """The whole torrent, with all its files. Returns False if you already had it (then it is completed)."""
        with self.lock:
            h, t, new = self._add_loose(path, btih, magnet, folder)
            if not t.get("todo"):
                t["todo"] = t["anotar"] = True
            if new:
                if donated:
                    t["donado"] = True
                self._add_handle(h)
            self._wants_more(h)
        self._save()
        return new

    def is_loose(self, h):
        """Does the engine have this torrent by files (not only by pieces of a package or a block)?"""
        t = self.jobs.get((h or "").lower()) or {}
        return bool(t.get("carpeta") or t.get("todo") or t.get("archivos") or t.get("pedido"))

    def has_loose(self):
        with self.lock:
            return any(self.is_loose(h) for h in self.jobs)

    def resolved(self, h):
        """None = no list of files yet; if not, (chosen, files in the torrent, chosen bytes).
        chosen = 0: the book was not in that torrent."""
        h = h.lower()
        if h in self.not_found:
            return 0, 0, 0
        with self.lock:
            t = self.jobs.get(h)
            if not t or t.get("pedido") or h not in self.layouts:
                return None
            real = [x for x in self.layouts[h] if x[2] is not None]
            if t.get("todo"):
                return len(real), len(real), sum(x[1] for x in real)
            mine = [a for a in (t.get("archivos") or {}).values() if not a.get("extra")]
            return len(mine), len(real), sum(a["tam"] for a in mine)

    def donate_range(self, path, btih, magnet, block, start, end):
        """A donated block: downloads and shares the bytes [start, end) of the torrent (global position), be it one giant
        file or many small ones. Nothing is taken out: it is so that the torrent is not lost."""
        h = self._id(path, btih, magnet)
        with self.lock:
            new = h not in self.jobs
            t = self.jobs.setdefault(h, {"ruta": path, "magnet": magnet, "libros": {}})
            t.setdefault("rangos", {})[str(block)] = [int(start), int(end) if end else None]
            if new:
                self._choose_root(t)
                self._add_handle(h)
            self._wants_more(h)
        self._save()

    def ranges_progress(self, h):
        """From 0 to 1: how much we have of the donated blocks of this torrent (None if there is no metadata yet)."""
        hd = self.handles.get(h)
        with self.lock:
            ranges = dict((self.jobs.get(h) or {}).get("rangos") or {})
        if not ranges or not hd or not hd.is_valid() or not hd.status().has_metadata:
            return None
        ti = hd.torrent_file()
        pieces = set()
        for s, e in ranges.values():
            pieces.update(self._pieces_of(ti, s, e))
        have = self.have(hd)
        return round(sum(have[p] for p in pieces) / max(1, len(pieces)), 3)

    def progress(self, h):
        """From 0 to 1: how much we have of what we want of this torrent."""
        hd = self.handles.get(h)
        if not hd or not hd.is_valid():
            return 0
        st = hd.status()
        return round(st.total_wanted_done / st.total_wanted, 3) if st.has_metadata and st.total_wanted else 0

    def size_of(self, h):
        """Bytes that what we want of this torrent takes (or will take)."""
        hd = self.handles.get(h)
        return hd.status().total_wanted if hd and hd.is_valid() else 0

    @staticmethod
    def have(hd):
        """[True, False...] by piece, in a single query (asking one by one is very slow)."""
        st = hd.status(lt.torrent_handle.query_pieces)
        bits = list(st.pieces)
        if not bits and st.has_metadata:
            bits = [bool(st.is_seeding)] * hd.torrent_file().num_pieces()
        return bits

    @staticmethod
    def _pieces_of(ti, s, e):
        total, plen = ti.total_size(), ti.piece_length()
        s, e = min(max(0, s), total - 1), min(e or total, total)
        return range(s // plen, (max(e, s + 1) - 1) // plen + 1)

    # ------------------------------------------------------------------ what is ours on the disk
    def _made_here(self, h, name):
        """Asked before a file is wanted: is the app the one that will make it? Not if there is something with its name."""
        base = self._base(h)
        return os.path.isdir(base) and not os.path.lexists(os.path.join(base, name))

    def _note(self, h, layout):
        """Before anything is written: which files of the torrent are not on the disk yet. Those are the only ones that the
        app will ever delete. What has no note (jobs of 1.5.0, or a disk that could not be read) counts as yours."""
        t = self.jobs[h]
        if not t.pop("anotar", None) or not t.get("carpeta") or not os.path.isdir(t["carpeta"]):
            return
        if "propio_parts" not in t:
            t["propio_parts"] = not os.path.lexists(os.path.join(t["carpeta"], f".{h}.parts"))
        if t.get("todo"):
            there, ours = {}, []
            for i, (_, _, name) in enumerate(layout):
                if name is not None:
                    folder, _, file = name.rpartition("/")
                    if folder not in there:  # one look at each folder: there can be 100,000 files
                        try:
                            there[folder] = {_plain(x) for x in os.listdir(os.path.join(t["carpeta"], folder))}
                        except FileNotFoundError:
                            there[folder] = set()
                        except OSError:
                            there[folder] = None
                    if there[folder] is None or _plain(file) in there[folder]:
                        continue
                if ours and ours[-1][1] == i:
                    ours[-1][1] = i + 1
                else:
                    ours.append([i, i + 1])
            t["propios"] = ours
        self.noted = True

    @staticmethod
    def _ours(t):
        return {i for s, e in t.get("propios") or [] for i in range(s, e)}

    @staticmethod
    def _whole(path, key, size):
        """Is that the whole book? True or False if it can be proved, None if not."""
        try:
            if os.path.getsize(path) != size:
                return False
            return md5_of(path) == key if re.fullmatch(r"[0-9a-f]{32}", key or "") else None
        except OSError:
            return None

    def _files_of(self, h, hd):
        """Its list of files, also just after opening, when the engine has not got to it yet."""
        layout = self.layouts.get(h)
        if layout is None and hd and hd.is_valid():
            ti = hd.torrent_file()
            layout = _Layout(ti) if ti else None
        return layout or []

    def is_lent(self, h):
        """Is it a whole torrent that you only lent space to?"""
        t = self.jobs.get(h) or {}
        return bool(t.get("carpeta")) and not self._keeps_files(t)

    def what_stays(self, h):
        """Of a torrent you lent space to, what remove() would leave on the disk because it cannot be sure that the app made
        it: {"bytes", "folder", "deletes": does something go?}. None if nothing stays."""
        with self.lock:
            t, hd = self.jobs.get(h) or {}, self.handles.get(h)
            if not self.is_lent(h) or not hd or not hd.is_valid():
                return None
            layout, ours, folder = self._files_of(h, hd), self._ours(t), os.path.join(t["carpeta"], t.get("raiz") or "")
            # while it looks at the disk, libtorrent says that it has nothing
            have = hd.file_progress() if layout and hd.status().state not in CHECKING else None
        stays = goes = 0
        size = lambda path: os.path.getsize(path) if os.path.isfile(path) else 0
        if not layout and t.get("raiz"):  # its state was lost: remove() leaves all there is
            stays = size(folder) + sum(size(os.path.join(d, f)) for d, _, fs in os.walk(folder) for f in fs)
        for i, (_, _, name) in enumerate(layout):
            if name is not None:
                n = have[i] if have else size(os.path.join(t["carpeta"], name))
                goes, stays = (goes + n, stays) if i in ours else (goes, stays + n)
        return {"bytes": stays, "folder": os.path.normpath(folder), "deletes": goes > 0} if stays else None

    def _sort_out(self, h, hd, t, layout, only=None):
        """Of the files of a torrent that is no longer wanted: (what may go, what stays). What may go: (path, key, size, does
        the torrent prove that it is half done). What stays: (path, key, size, is it whole, is it ours)."""
        go, stay = [], []
        if not hd or not hd.is_valid() or not layout:
            return go, stay
        files, ours, lent = t.get("archivos") or {}, self._ours(t), not self._keeps_files(t)
        # while it looks at the disk, libtorrent says that it has nothing
        sure = hd.status().state not in CHECKING and h not in self.recheck
        plen, bits = hd.torrent_file().piece_length(), self.have(hd)
        with self.lock:
            others = {os.path.normcase(self.path_of(k, a)) for k, x in self.jobs.items() if k != h and x.get("carpeta")
                      for a in (x.get("archivos") or {}).values()}
        for i, (begin, size, name) in enumerate(layout):
            a = files.get(str(i))
            if name is None or not (a or t.get("todo")) or (a and a["estado"] == "borrado") or (only is not None and str(i) not in only):
                continue
            path = os.path.normpath(os.path.join(t["carpeta"], a["nombre"] if a else name))
            key, own = a["clave"] if a else self.key_of(name), a.get("propio") is True if a else i in ours
            own = own and os.path.normcase(path) not in others
            if own and lent:
                go.append((path, None, size, True))
                continue
            done = bool(a and a["estado"] == "listo") or not size or all(bits[begin // plen:(begin + size - 1) // plen + 1])
            if done or not own or not sure:
                stay.append((path, key, size, done, own))
                continue
            half = not all(bits[-(-begin // plen):(begin + size) // plen])  # the pieces that are only of this file
            # of a whole torrent, reading again what the pieces already say could take hours
            go.append((path, key if a or not half else None, size, half))
        return go, stay

    def _is_half(self, path, key, size, half):
        whole = self._whole(path, key, size)
        return whole is False or bool(half and whole is None)

    def _remove(self, h):
        """Takes a torrent out. Returns its job, what _sort_out says that stays, and if its list of files was known."""
        with self.lock:
            hd = self.handles.pop(h, None)
            t = self.jobs.pop(h, None) or {}
            layout = self._files_of(h, hd)
            self.layouts.pop(h, None)
            go, stay = self._sort_out(h, hd, t, layout) if t.get("carpeta") else ([], [])
            for s in (self.applied, self.recheck, self.finished, self.readd):
                s.discard(h)
            for d in (self.seen, self.counts, self.faults, self.waits, self.extras_checked, self.extras_next):
                d.pop(h, None)
            if hd and t.get("carpeta"):
                self.ses.remove_torrent(hd)
            elif hd:  # a package or a block, in a folder of the app with nothing else in it
                self.ses.remove_torrent(hd, lt.session.delete_files)
        if hd and t.get("propio_parts"):
            go.append((os.path.join(t["carpeta"], f".{h}.parts"), None, -1, True))
        if go:
            threading.Thread(target=self._delete, args=(h, go, None if self._keeps_files(t) else t["carpeta"]), daemon=True).start()
        try:
            os.remove(os.path.join(self.resume_dir, h + ".fastresume"))
        except OSError:
            pass
        self._save()
        return t, stay, bool(layout)

    def remove(self, h):
        """Stops sharing a torrent. What was lent, the pieces of packages and the half-done files are deleted, if the app made
        them; the books you downloaded to your folder stay, and so does everything that was there before or cannot be
        proved to be half done. Returns (where the books are, where something unfinished stays), or None."""
        t, stay, listed = self._remove(h)
        left = half = None
        if not listed and t.get("carpeta") and t.get("raiz") and os.path.lexists(os.path.join(t["carpeta"], t["raiz"])):
            left = os.path.join(t["carpeta"], t["raiz"])  # its state was lost: nothing was touched
        for path, _, _, done, own in stay:
            if (done or not own) and not left and os.path.lexists(path):
                inside = os.path.relpath(path, t["carpeta"]).split(os.sep)
                left = os.path.join(t["carpeta"], inside[0])
            if not done and not half and os.path.lexists(path):
                half = os.path.dirname(path)
            if left and half:
                break
        return left, half

    def coming(self, h, key):
        """What there is to stop of a book that is not ready: (its files, is it in a package, was it only asked for). Of a
        whole torrent nothing: there every file is wanted."""
        with self.lock:
            t = self.jobs.get(h)
            if not t or t.get("todo"):
                return [], False, False
            half = [i for i, a in (t.get("archivos") or {}).items() if a.get("clave") == key and a["estado"] == "bajando" and not a.get("extra")]
            book = t["libros"].get(key)
            packed = bool(book) and book["estado"] not in ("listo", "borrado") and not book.get("regalo")
            return half, packed, key in (t.get("pedido") or {}).get("claves", [])

    def cancel(self, h, key):
        """You no longer want a book that is still coming: only what no other book needs stops. What is ready stays, and is
        still shared. Returns None if nothing stopped; if not, {"stays": the folder where its file is still, "whole":
        None if it cannot be known}."""
        with self.lock:
            half, packed, asked = self.coming(h, key)
            if not (half or packed or asked):
                return None
            t = self.jobs[h]
            p, files, books = t.get("pedido") or {"claves": [], "nombres": []}, t.get("archivos") or {}, t["libros"]
            self.log(f"{self._short(h)}: ya no quieres {key}, así que dejo de bajarlo.")
            go, stay = self._sort_out(h, self.handles.get(h), t, self._files_of(h, self.handles.get(h)), half) if half and t.get("carpeta") else ([], [])
            stay += [(*x[:3], True, True) for x in go if os.path.lexists(x[0]) and not self._is_half(*x)]
            if not (set(p["claves"]) - {key} or p["nombres"] or set(files) - set(half) or set(books) - ({key} if packed else set()) or t.get("rangos")):
                self._remove(h)
            else:
                if key in p["claves"]:
                    p["claves"].remove(key)
                    if not p["claves"] and not p["nombres"]:
                        t.pop("pedido", None)
                if packed:
                    del books[key]
                for i in half:
                    files.pop(i)
                gone = {x[0] for x in go} - {x[0] for x in stay}
                if gone:
                    self._drop_half(h, gone)
                self.seen.pop(h, None)
                self.applied.discard(h)
        self._save()
        for path, k, size, done, _ in stay:
            if os.path.lexists(path):
                return {"stays": os.path.dirname(path), "whole": done or self._whole(path, k, size)}
        return {"stays": None, "whole": False}

    def _drop_half(self, h, paths):
        """Deletes half-done files of a torrent that goes on. libtorrent has them open, and it also keeps in them the pieces
        they share with their neighbors: it lets go of the torrent, and takes it back looking again at what there is."""
        hd = self.handles.pop(h, None)
        if hd and hd.is_valid():
            self.ses.remove_torrent(hd)
        for path in paths:
            for _ in range(30):
                try:
                    os.remove(path)
                except FileNotFoundError:
                    break
                except OSError:
                    time.sleep(0.1)
                    continue
                break
        self.recheck.add(h)
        self._add_handle(h)

    @staticmethod
    def _keeps_files(t):
        """Do its files stay when it is removed? Yes if you downloaded them for you; not if it was only lent space."""
        return bool(t.get("carpeta")) and not (t.get("donado") and not t.get("archivos"))

    def _delete(self, h, go, lent):
        """Deletes what _sort_out allowed, looking at each file once more; libtorrent can take a moment to let go of them."""
        time.sleep(0.5)
        paths = [x[0] for x in go if x[1] is None and x[3] or self._is_half(*x)]
        for _ in range(20):
            left = []
            for r in paths:
                with self.lock:
                    if h in self.jobs:  # it was asked for again meanwhile, and these files are its own now
                        return
                    try:
                        os.remove(r)
                    except FileNotFoundError:
                        pass
                    except OSError:
                        left.append(r)
            if not left:
                break
            paths = left
            time.sleep(0.5)
        folders = {os.path.dirname(x[0]) for x in go} if lent else ()
        for d in sorted(folders, key=len, reverse=True):
            while _inside(d, lent):
                try:
                    os.rmdir(d)  # only if it is empty
                except OSError:
                    break
                d = os.path.dirname(d)

    # ------------------------------------------------------------------ loose files
    def _short(self, h):
        return self.jobs[h]["ruta"].rsplit("/", 1)[-1]

    def path_of(self, h, a):
        """Where a chosen file is on the disk."""
        return os.path.normpath(a.get("copia") or os.path.join(self._base(h), a["nombre"]))

    def _layout(self, h, ti):
        if h not in self.layouts:
            layout = _Layout(ti)
            # a whole torrent can have 100,000 files: libtorrent already has the list, and it is not copied
            self.layouts[h] = layout if self.jobs[h].get("todo") else list(layout)
            name = next((x[2] for x in layout if x[2]), None)
            if name:
                self.jobs[h]["raiz"] = name.split("/")[0]
        return self.layouts[h]

    def _resolve(self, h, layout):
        """The list of files is here: look for the ones asked for. Returns False if none of them came."""
        t = self.jobs[h]
        p = t.get("pedido")
        if not p:
            return True
        if not self._folder_missing(h):
            self._mark_deleted(h)  # you may have deleted one while we were open, and that is why you ask for it
        keys, names = set(p["claves"]), set(p["nombres"])
        files, n, ours = t.setdefault("archivos", {}), 0, self._ours(t)
        self.noted = True
        for i, (_, size, name) in enumerate(layout):
            if name is None:
                continue
            key = self.key_of(name)
            if key not in keys and os.path.basename(name) not in names:
                continue
            n += 1
            a = files.get(str(i))
            if a is None:
                files[str(i)] = {"clave": key, "nombre": name, "tam": size, "estado": "bajando",
                                 "propio": i in ours if t.get("todo") else self._made_here(h, name)}
            else:
                a.pop("extra", None)
                if a["estado"] == "borrado":  # you deleted it and ask for it again
                    a["estado"] = "bajando"
                    a.pop("copia", None)
                    a["propio"] = self._made_here(h, a["nombre"])
                    self.recheck.add(h)
        t.pop("pedido", None)
        self.seen.pop(h, None)
        self.dirty = True
        if not n:
            self.not_found.add(h)
            self.log(f"  ! {self._short(h)}: el libro no está dentro de este torrent "
                          "(el catálogo de AA se equivoca a veces); no se baja nada de él.")
            if not files and not t.get("todo") and not t["libros"] and not t.get("rangos"):
                self.remove(h)
                return False
        return True

    def _file_priorities(self, t, layout):
        """Which files are written in your folder. What is left over of the pieces shared with their neighbors is kept
        apart by libtorrent, in a .parts file, so that those pieces can still be shared."""
        fp = [NORMAL if t.get("todo") and x[2] is not None else 0 for x in layout]
        for i, a in (t.get("archivos") or {}).items():
            fp[int(i)] = 0 if a["estado"] == "borrado" else NORMAL
        for book in t["libros"].values():  # package books: their file has to exist to take them out
            if "_s" in book:
                for i, (begin, size, name) in enumerate(layout):
                    if name is not None and begin < book["_e"] and begin + size > book["_s"]:
                        fp[i] = fp[i] or 1
        return fp

    def _check_files(self, h, hd, st):
        """Marks as ready the chosen files that are complete and checked."""
        t = self.jobs.get(h)
        if not t or not self.is_loose(h) or h not in self.layouts:
            return False
        if st.state in CHECKING \
                or self.seen.get(h) == st.num_pieces:
            return False
        plen, bits, t0 = hd.torrent_file().piece_length(), self.have(hd), time.time()
        pending, changed, flushed = False, False, False
        with self.lock:
            pend = [(int(i), a) for i, a in (t.get("archivos") or {}).items() if a["estado"] == "bajando"]
        for i, a in pend:
            begin, size, _ = self.layouts[h][i]
            if size and not all(bits[begin // plen:(begin + size - 1) // plen + 1]):
                continue
            if time.time() - t0 > 3:  # do not stop the engine: the others in the next round
                pending = self.hurry = True
                break
            if not flushed:
                hd.flush_cache()
                flushed = True
            if self._verify(h, hd, a):
                changed = True
            else:
                pending = True
        if not pending:
            self.seen[h] = st.num_pieces
            if t.get("todo") and not t.get("completo") and bits and all(bits):
                t["completo"] = changed = True
                self.log(f"Torrent completo: {self._short(h)}")
            if t.get("carpeta") and not t.get("todo") and t.get("archivos") and \
                    all(a["estado"] != "bajando" for a in t["archivos"].values()):
                changed |= self._extras(h, bits, plen)
        if changed:
            self.dirty = True
            self.to_save.add(h)
            self.on_finished()
        return changed

    def _verify(self, h, hd, a):
        """The file has all its pieces (verified by the torrent): check that it is whole on the disk and that it is the one
        in the catalog. Returns False if it has to be looked at again."""
        source = os.path.join(self._base(h), a["nombre"])
        elapsed = time.time() - a.setdefault("_t", time.time())  # the disk can take a while to write the last bit
        if time.time() < a.get("_n", 0):
            return False
        try:
            if os.path.getsize(source) != a["tam"]:
                raise OSError("a medias")
            if re.fullmatch(r"[0-9a-f]{32}", a.get("clave") or ""):
                if md5_of(source) != a["clave"]:
                    if elapsed < SETTLE:  # it looks again after 2, 4, 8, 16... seconds
                        a["_n"] = time.time() + max(2, elapsed)
                        hd.flush_cache()
                        return False
                    a["distinto"] = True
            if not self.jobs[h].get("carpeta"):
                a["copia"] = self._copy(source, self.jobs[h].get("destino") or self.folder)
        except OSError as e:
            if elapsed > SETTLE:
                self.log(f"ERROR con {os.path.basename(a['nombre'])}: {e}")
                a.pop("_t", None)
                hd.force_recheck()
            return False
        a.pop("_t", None)
        a.pop("_n", None)
        a["estado"] = "listo"
        self.log(f"Listo: {os.path.basename(a['nombre'])}")
        if a.get("distinto"):
            self.log(f"  ! {os.path.basename(a['nombre'])}: viene así en el torrent, pero no es igual al del catálogo.")
        return True

    @staticmethod
    def _copy(source, folder):
        """A book of a torrent that lives in data/pieces: to your folder, without taking the space twice if possible."""
        os.makedirs(folder, exist_ok=True)
        base, ext = os.path.splitext(os.path.join(folder, os.path.basename(source)))
        target, k = base + ext, 2
        while os.path.exists(target):
            if os.path.samefile(target, source):
                return target
            target = f"{base} ({k}){ext}"
            k += 1
        try:
            os.link(source, target)
        except OSError:  # another disk
            shutil.copyfile(source, target + ".parcial")
            os.replace(target + ".parcial", target)
        return target

    def _extras(self, h, bits, plen):
        """Books that you did not choose but that came whole in the same pieces: they are taken out of the .parts to your
        folder without downloading anything else."""
        t, layout = self.jobs[h], self.layouts[h]
        mine = set()
        for i, a in t["archivos"].items():
            begin, size, _ = layout[int(i)]
            if size and a["estado"] != "borrado":
                mine.update(range(begin // plen, (begin + size - 1) // plen + 1))
        n = 0
        for i, (begin, size, name) in enumerate(layout):
            if name is None or not size or str(i) in t["archivos"] or begin // plen not in mine:
                continue
            if all(p in mine and bits[p] for p in range(begin // plen, (begin + size - 1) // plen + 1)):
                key = self.key_of(name)
                if self.want_extra(key):
                    t["archivos"][str(i)] = {"clave": key, "nombre": name, "tam": size, "estado": "bajando", "extra": True,
                                                "propio": self._made_here(h, name)}
                    self.noted = True
                    n += 1
        if n:
            self.log(f"{n} libro(s) más venían completos en esas piezas: los guardo también como extras.")
            self.applied.discard(h)
            self.seen.pop(h, None)
        return bool(n)

    def extras(self):
        """The extra books that are on the disk: [{"h", "id", "clave", "ruta", "tam"}]. Not the ones of a torrent that you
        share whole: there they are part of it."""
        out = []
        with self.lock:
            for h, t in self.jobs.items():
                if t.get("todo") or t.get("donado"):
                    continue
                for md5, book in t["libros"].items():
                    if book.get("regalo") and book["estado"] == "listo" and book.get("ruta_local") and book.get("propio") is not False:
                        out.append({"h": h, "id": md5, "clave": md5, "ruta": os.path.normpath(book["ruta_local"]), "tam": book.get("tam") or 0})
                if t.get("carpeta"):
                    for i, a in (t.get("archivos") or {}).items():
                        if a.get("extra") and a["estado"] == "listo" and not a.get("copia") and a.get("propio") is not False:
                            out.append({"h": h, "id": i, "clave": a["clave"], "ruta": self.path_of(h, a), "tam": a["tam"]})
        return out

    def remove_extra(self, h, id):
        """Deletes an extra book from your folder and remembers it, so that it does not come back by itself. Only if it is
        the same as when it came, and if what you share does not need it. Returns the bytes freed, or None if it stays."""
        with self.lock:
            t = self.jobs.get(h) or {}
            loose = id in (t.get("archivos") or {})
            x = t["archivos"][id] if loose else (t.get("libros") or {}).get(id) or {}
            if t.get("todo") or t.get("donado") or x.get("estado") != "listo" or not x.get("extra" if loose else "regalo") or x.get("copia") \
                    or x.get("propio") is False:  # it was there before
                return None
            path = self.path_of(h, x) if loose else x.get("ruta_local") or ""
            root = t.get("carpeta") if loose else os.path.join(self.folder, "Extras")
        if not root or not _inside(path, root):
            return None
        try:
            before = os.stat(path)
            if not (self._in_parts(h, int(id), path) if loose else md5_of(path) == id):
                return None
            with self.lock:
                now = os.stat(path)
                if self.jobs.get(h) is not t or x["estado"] != "listo" or not x.get("extra" if loose else "regalo") \
                        or (now.st_size, now.st_mtime_ns) != (before.st_size, before.st_mtime_ns):
                    return None  # it changed while it was being checked
                os.remove(path)
                x["estado"] = "borrado"
                self.dirty = True
                if loose:
                    # at once: from now on libtorrent reads its own copy. If somebody asks for that piece while it still
                    # looks for the file, the torrent stops until it is tried again
                    self.handles[h].file_priority(int(id), 0)
                    self.applied.discard(h)
                    self.to_save.add(h)
        except OSError:  # in use, without permission or no longer there
            return None
        return now.st_size if now.st_nlink == 1 else 0

    def _in_parts(self, h, index, path):
        """Does the .parts file have the same bytes as this file? libtorrent keeps there whole the pieces that a book shares
        with its neighbors. If it does, the file is a second copy, and without it everything is still shared."""
        hd, layout = self.handles.get(h), self.layouts.get(h)
        if not hd or not hd.is_valid() or not layout:
            return False
        begin, size, _ = layout[index]
        ti = hd.torrent_file()
        plen, n = ti.piece_length(), ti.num_pieces()
        with open(os.path.join(self._base(h), f".{h}.parts"), "rb") as parts, open(path, "rb") as fh:
            head = parts.read(8 + 4 * n)  # number of pieces, their size, and in which place each one is
            if len(head) < 8 + 4 * n or struct.unpack(">2I", head[:8]) != (n, plen) or os.fstat(fh.fileno()).st_size != size:
                return False
            places, start = struct.unpack(f">{n}I", head[8:]), (8 + 4 * n + 1023) // 1024 * 1024
            pos = begin
            while pos < begin + size:
                p, inside = divmod(pos, plen)
                take = min(plen - inside, begin + size - pos, CHUNK)
                if places[p] == 0xFFFFFFFF:
                    return False
                parts.seek(start + places[p] * plen + inside)
                mine = fh.read(take)
                if len(mine) != take or parts.read(take) != mine:
                    return False
                pos += take
        return True

    def rename(self, h, index, new):
        """Changes the name of a file on the disk without ceasing to share it. "new" is relative to its folder."""
        r = self.rename_many([(h, index, new)])[0]
        if isinstance(r, OSError):
            raise r
        return r

    def rename_many(self, items):
        """rename() for many: [(btih, index, new name)]. For each one True, False or the error. The new names are written down
        before touching anything: if the app is killed halfway, it knows its files by either of the two (_find_renamed)."""
        out, todo = [False] * len(items), []
        with self.lock:
            for n, (h, index, new) in enumerate(items):
                a, hd = ((self.jobs.get(h) or {}).get("archivos") or {}).get(str(index)), self.handles.get(h)
                if not a or a["estado"] != "listo" or not hd or not hd.is_valid():
                    continue
                copy = a.get("copia")
                target = os.path.join(os.path.dirname(copy), os.path.basename(new)) if copy else os.path.join(self._base(h), new)
                if not _taken(target, self.path_of(h, a)):
                    a["nuevo"] = target if copy else new
                    todo.append((n, hd, index, a, new, copy, target))
            try:
                if todo:
                    self._save()
            except OSError:  # without writing it down, better not
                for x in todo:
                    x[3].pop("nuevo", None)
                return out
        for n, hd, index, a, new, copy, target in todo:
            out[n] = True
            if not copy:
                hd.rename_file(int(index), new)  # the result comes as an alert (_renamed)
                continue
            with self.lock:
                try:
                    os.rename(copy, target)
                    a["copia"] = target
                except OSError as e:
                    out[n] = e
                a.pop("nuevo", None)
                self.dirty = True
        return out

    def _renamed(self, alert, failed=False):
        h = str(alert.handle.info_hashes().v1).lower()
        with self.lock:
            a = ((self.jobs.get(h) or {}).get("archivos") or {}).get(str(int(alert.index)))
            if a:
                a.pop("nuevo", None)
                if not failed:
                    new = alert.new_name  # a function in libtorrent 2; a property in other versions
                    a["nombre"] = (new() if callable(new) else new).replace("\\", "/")
                self.dirty = True
                self.to_save.add(h)

    def _find_renamed(self, h, names):
        """When opening: files that got another name just before the app was killed. The new name was written down, or
        libtorrent knows it ("names": the ones of its own state)."""
        for i, a in (self.jobs[h].get("archivos") or {}).items():
            noted, old = a.pop("nuevo", None), self.path_of(h, a)
            for new in (noted, None if a.get("copia") else names.get(int(i))):
                if not new or os.path.lexists(old):
                    continue
                try:
                    if os.path.getsize(os.path.join(self._base(h), new)) != a["tam"]:
                        continue
                except OSError:
                    continue
                a["copia" if a.get("copia") else "nombre"] = new if a.get("copia") else new.replace("\\", "/")
                self.dirty = True
                break

    def files(self):
        """All the chosen files, for "My Books". The rest of a torrent that you share whole is in whole()."""
        out = []
        for h, t in list(self.jobs.items()):
            layout, hd = self.layouts.get(h), self.handles.get(h)
            if not self.is_loose(h) or not layout or not hd or not hd.is_valid():
                continue
            with self.lock:
                chosen = {int(i): dict(a) for i, a in (t.get("archivos") or {}).items()}
            if not chosen:
                continue
            done = hd.file_progress(lt.torrent_handle.piece_granularity)
            uploaded, base = hd.status().all_time_upload, self._base(h)
            for i, a in sorted(chosen.items()):
                _, size, name = layout[i]
                if name is None or a["estado"] == "borrado":
                    continue
                prog = min(1, done[i] / size) if size and i < len(done) else 0
                prog = 1 if a["estado"] == "listo" else min(prog, 0.999)  # 0.999: still to be checked
                out.append({"btih": h, "indice": i, "clave": a["clave"], "nombre": a["nombre"], "tam": size,
                            "progreso": prog, "ruta": self.path_of(h, a), "extra": bool(a.get("extra")),
                            "torrent": self._short(h), "subido": uploaded})
        return out

    def whole(self):
        """The torrents you share whole, one entry each. "_root" is where it is on the disk."""
        out = []
        for h, t in list(self.jobs.items()):
            hd = self.handles.get(h)
            if not t.get("todo") or not hd or not hd.is_valid():
                continue
            st, base = hd.status(), os.path.normpath(self._base(h))
            n, ready, books = self._count_whole(h, hd, st) if h in self.layouts else (0, 0, 0)
            out.append({"hash": h, "name": self._short(h), "via": "engine", "donated": bool(t.get("donado")),
                        "size": st.total_wanted, "progress": st.total_wanted_done / st.total_wanted if st.total_wanted else 0,
                        "state": "error" if h in self.faults else "" if st.has_metadata else "metaDL",
                        "down": st.download_rate, "up": st.upload_rate, "given": st.all_time_upload, "files": n, "ready": ready,
                        "_books": books, "_base": base,
                        "_root": os.path.join(base, t["raiz"]) if t.get("raiz") else ""})
        return out

    def whole_files(self, h):
        """[(index, name, size, progress)] of a torrent that you share whole. Only for when somebody opens it."""
        hd, layout = self.handles.get(h), self.layouts.get(h)
        if not hd or not hd.is_valid() or not layout:
            return []
        done = hd.file_progress(lt.torrent_handle.piece_granularity)
        return [(i, name, size, min(1, done[i] / size) if size and i < len(done) else 1)
                for i, (_, size, name) in enumerate(layout) if name is not None]

    def _count_whole(self, h, hd, st=None):
        """(files, complete ones, complete ones with the id of a book that you had not chosen one by one). Going through
        all the files takes time: only if there are new pieces, and every 30 seconds at most."""
        st = st or hd.status()
        hit = self.counts.get(h)
        if hit and (hit[0] == st.num_pieces or 0 <= time.time() - hit[1] < 30 and not st.is_seeding):
            return hit[2]
        done = hd.file_progress(lt.torrent_handle.piece_granularity)
        mine = (self.jobs.get(h) or {}).get("archivos") or {}
        n = ready = books = 0
        for i, (_, size, name) in enumerate(self.layouts[h]):
            if name is None:
                continue
            n += 1
            if i < len(done) and done[i] >= size:
                ready += 1
                books += str(i) not in mine and bool(self.key_of(name))
        self.counts[h] = (st.num_pieces, time.time(), (n, ready, books))
        return n, ready, books

    def totals(self, only_loose=False):
        """What you share by torrent: [(btih, complete books, bytes)]."""
        out = []
        for h, t in list(self.jobs.items()):
            hd = self.handles.get(h)
            if not hd or not hd.is_valid() or (only_loose and not self.is_loose(h)):
                continue
            n = sum(book["estado"] == "listo" for book in list(t["libros"].values())) + self._count_complete(h, t, hd)[1]
            out.append((h, n, hd.status().total_wanted_done))
        return out

    def _count_complete(self, h, t, hd):
        """(files we want, how many are complete) of a torrent by files."""
        if t.get("todo") and h in self.layouts:
            return self._count_whole(h, hd)[:2]
        mine = [a for a in list((t.get("archivos") or {}).values()) if a["estado"] != "borrado"]
        return len(mine), sum(a["estado"] == "listo" for a in mine)

    # ------------------------------------------------------------------ disk faults
    def _fault(self, h, reason):
        before = self.faults.get(h)
        if not before or before["motivo"] != reason:
            self.log(f"{self._short(h)}: {reason}. Lo reintento cada 30 segundos.")
        self.faults[h] = {"motivo": reason, "t": time.time()}

    def _handle_fault(self, h, hd, st):
        """Disk full, no permission, folder gone...: it says so and tries again by itself. True = it still fails."""
        n, f = st.errc.value(), self.faults.get(h)
        # libtorrent stops downloading (upload_mode) when it cannot write
        stuck = h in self.applied and bool(st.flags & lt.torrent_flags.upload_mode)
        if not n and not stuck:
            if f and time.time() - f["t"] > 10:  # it held after trying again
                self.faults.pop(h, None)
                self.log(f"{self._short(h)}: ya puedo seguir.")
            return False
        if f and time.time() - f["t"] < 30:
            return True
        reason = self.disk_reasons.pop(h, None)
        self._fault(h, REASONS.get(n) or reason or (f["motivo"] if f else f"error de disco {n}"))
        if self._folder_missing(h):
            return True
        if self._mark_deleted(h):
            self.applied.discard(h)
        hd.clear_error()
        if h in self.applied:
            hd.unset_flags(lt.torrent_flags.upload_mode)
        hd.resume()
        return True

    def _file_index(self, fs, file):
        if file:
            a = file.replace("\\", "/").lower()
            for i in range(fs.num_files()):
                p = fs.file_path(i).replace("\\", "/").lower()
                if p == a or p.endswith("/" + a):
                    return i
            return None
        # a package of a single file (or the biggest one)
        return max(range(fs.num_files()), key=fs.file_size)

    def _range(self, book):
        """Bytes (relative to the file inside the torrent) to download for this book."""
        if book.get("tipo") == "zip":
            s = book["inicio"] - (book.get("cab") or 30)
            e = book.get("fin") or (book["inicio"] + (book.get("tam") or 0))
        else:  # tar: the 512-byte header is right before the data
            s = max(0, book["inicio"] - 512)
            e = book["inicio"] + (book.get("tam") or 0)
        return s, e

    def _apply(self, h):
        hd = self.handles.get(h)
        if not hd or not hd.is_valid() or not hd.status().has_metadata:
            return False
        ti = hd.torrent_file()
        fs, plen = ti.files(), ti.piece_length()
        prios = [0] * ti.num_pieces()
        with self.lock:
            t = self.jobs.get(h)
            if t is None:
                return False
            layout = self._layout(h, ti)
            self._note(h, layout)
            if not self._resolve(h, layout):
                return False
            if self.noted:  # on the disk before the first byte. If it cannot be written, those files will count as yours
                try:
                    self._save()
                    self.noted = False
                except OSError:
                    pass
            for book in t["libros"].values():
                if book.get("global"):  # positions counted from the start of the torrent (scihub)
                    base = 0
                else:
                    i = self._file_index(fs, book.get("archivo"))
                    if i is None:
                        book["estado"], book["error"] = "error", f"no encuentro {book.get('archivo')} en el torrent"
                        continue
                    base = fs.file_offset(i)
                s, e = self._range(book)
                book["_s"], book["_e"] = base + s, base + e
                book["_p"] = list(range(book["_s"] // plen, (max(book["_e"], book["_s"] + 1) - 1) // plen + 1))
                # the pieces of books that are ready stay, to keep sharing them
                for p in book["_p"]:
                    prios[p] = PRIO
                if book["estado"] == "esperando":
                    book["estado"] = "bajando"
            for s_, e_ in (t.get("rangos") or {}).values():
                for p in self._pieces_of(ti, s_, e_):
                    prios[p] = 1  # donated blocks: normal priority (your books go first)
            fp = self._file_priorities(t, layout)
        if t.get("carpeta"):
            # libtorrent applies the file priorities with a delay, and by doing so it overwrites the ones of the pieces:
            # wait (without asking for anything) until they are set, and only then go on
            now = [0 if x[2] is None else v for x, v in zip(layout, hd.get_file_priorities())]
            if now != fp and self.waits.get(h, 0) < 10:
                self.waits[h] = self.waits.get(h, 0) + 1
                hd.set_flags(lt.torrent_flags.upload_mode)
                hd.prioritize_files(fp)
                return False
            self.waits.pop(h, None)
        if not t.get("carpeta") or t["libros"] or t.get("rangos"):
            for (begin, size, _), v in zip(layout, fp):
                if v == NORMAL and size:
                    for p in range(begin // plen, (begin + size - 1) // plen + 1):
                        prios[p] = max(prios[p], NORMAL)
            hd.prioritize_pieces(prios)
        hd.unset_flags(lt.torrent_flags.upload_mode)
        hd.resume()
        if h in self.recheck:
            self.recheck.discard(h)
            hd.force_recheck()
        if h in self.finished:
            # It had finished and now something more is wanted. When it finishes, libtorrent drops the seeders and does not
            # call them again (if the torrent has only one, it would stay stopped): it is added again.
            self.finished.discard(h)
            if not hd.status().is_finished:
                self.readd.add(h)
        self.seen.pop(h, None)
        self.applied.add(h)
        self.to_save.add(h)
        return True

    def _extract(self, h, book):
        """Takes a book out of its package. It goes through memory bit by bit: some comics and scans take GBs."""
        hd = self.handles[h]
        hd.flush_cache()
        folder = os.path.join(self.folder, "Extras") if book.get("regalo") else self.folder
        os.makedirs(folder, exist_ok=True)
        target = os.path.join(folder, self.name_for(book))
        base, ext = os.path.splitext(target)
        k = 2
        while os.path.exists(target) and md5_of(target) != book["md5"]:
            target = f"{base} ({k}){ext}"
            k += 1
        if os.path.exists(target):  # the same book was there: it is left as it is
            book.setdefault("propio", False)
            return target
        tmp, m = target + ".parcial", hashlib.md5()
        try:
            with open(tmp, "wb") as fh:
                for chunk in self._content(h, hd.torrent_file().files(), book):
                    m.update(chunk)
                    fh.write(chunk)
            if m.hexdigest() != book["md5"]:
                raise ValueError("el md5 no coincide")
            os.replace(tmp, target)
            book["propio"] = True
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        return target

    def _content(self, h, fs, book):
        """The bytes of the book itself, without what the package puts around them."""
        s, e = book["_s"], book["_e"]
        if book.get("tipo") == "zip":
            head = b"".join(self._read(h, fs, s, min(s + 30, e)))
            if head[:4] != b"PK\x03\x04":
                raise ValueError("la cabecera zip no está donde se esperaba")
            method, = struct.unpack("<H", head[8:10])
            n, x = struct.unpack("<HH", head[26:30])
            if method not in (0, 8):
                raise ValueError(f"compresión zip {method} no soportada")
            body = self._read(h, fs, s + 30 + n + x, e)
            return inflate(body) if method == 8 else body
        header = b"".join(self._read(h, fs, s, min(s + 512, e))) if book["inicio"] >= 512 else b""
        s += len(header)
        try:
            size = int(header[124:136].strip(b"\0 ") or b"0", 8) if header else 0
        except ValueError:
            size = 0
        return self._read(h, fs, s, s + size if size and size <= e - s else e)

    def _read(self, h, fs, s, e):
        """The bytes [s, e) of the torrent (global position), bit by bit, even if they cross from one file to another."""
        for i in range(fs.num_files()):
            a = fs.file_offset(i)
            b = a + fs.file_size(i)
            if b <= s or a >= e:
                continue
            mine = (self.jobs[h].get("archivos") or {}).get(str(i))  # it can have another name
            with open(os.path.join(self._base(h), mine["nombre"] if mine else fs.file_path(i)), "rb") as fh:
                fh.seek(max(s, a) - a)
                left = min(e, b) - max(s, a)
                while left > 0:
                    chunk = fh.read(min(left, CHUNK))
                    if not chunk:  # the disk has not written the end yet: the md5 will say so
                        break
                    left -= len(chunk)
                    yield chunk

    def _check(self):
        changed = False
        for h in [h for h in list(self.jobs) if h not in self.handles]:  # its drive was not there when we started
            if time.time() - self.faults.get(h, {"t": 0})["t"] > 30:
                with self.lock:
                    if h in self.jobs and h not in self.handles:
                        self._add_handle(h)
        for h, hd in list(self.handles.items()):
            if not hd.is_valid() or h not in self.jobs:
                continue
            st = hd.status()
            if self._handle_fault(h, hd, st):
                continue
            if h not in self.applied and not self._apply(h):
                continue
            self._check_files(h, hd, st)
            with self.lock:
                pend = [book for book in self.jobs.get(h, {}).get("libros", {}).values()
                        if book["estado"] == "bajando" and "_p" in book]
            for book in pend:
                if time.time() >= self.retry_at.get((h, book["md5"]), 0) and all(hd.have_piece(p) for p in book["_p"]):
                    try:
                        book["ruta_local"] = self._extract(h, book)
                        book["estado"] = "listo"
                        self.log(f"Listo (por piezas): {os.path.basename(book['ruta_local'])}")
                    except Exception as e:  # noqa: BLE001
                        book["intentos"] = book.get("intentos", 0) + 1
                        # the disk can take a while to write the last pieces: a good book looks broken until then
                        self.retry_at[h, book["md5"]] = time.time() + 2 ** book["intentos"]
                        if book["intentos"] >= 6:
                            book["estado"], book["error"] = "error", str(e)
                            self.log(f"ERROR con {book['md5']}: {e}")
                    changed = True
            t = self.jobs.get(h) or {}
            if self.neighbors and not t.get("carpeta") and not t.get("todo") and time.time() >= self.extras_next.get(h, (0, 0))[0]:
                try:
                    changed |= self._find_extras(h, hd)
                except Exception as e:  # noqa: BLE001 - the server may not be there
                    if h not in self.jobs:  # you removed it meanwhile
                        continue
                    self.extras_checked[h] = -1
                    fails = self.extras_next.get(h, (0, 0))[1] + 1  # a busy server is not helped by asking again at once
                    self.extras_next[h] = (time.time() + min(EXTRAS_WAIT * 2 ** (fails - 1), 3600), fails)
                    self.log(f"no pude buscar libros de regalo: {e}")
        if changed:
            self._save()

    def _find_extras(self, h, hd):
        """The downloaded pieces bring other whole books: ask the server for them and take them out too."""
        st = hd.status()
        if not st.has_metadata:
            return False
        ti = hd.torrent_file()
        plen, n, total = ti.piece_length(), ti.num_pieces(), ti.total_size()
        if self.extras_checked.get(h) == st.num_pieces:
            return False
        bits = self.have(hd)
        have = [p for p in range(n) if bits[p]]
        if not have or self.extras_checked.get(h) == len(have):
            return False
        self.extras_checked[h] = len(have)
        ranges, begin, prev = [], have[0], have[0]
        for p in have[1:] + [None]:
            if p is not None and p == prev + 1:
                prev = p
                continue
            ranges.append([begin * plen, min((prev + 1) * plen, total)])
            if p is not None:
                begin = prev = p
        with self.lock:
            path = self.jobs[h]["ruta"]
        added = 0
        found = self.neighbors(path, ranges)
        self.extras_next[h] = (time.time() + EXTRAS_WAIT, 0)  # a download gets pieces all the time: one question for many
        for book in found:
            with self.lock:
                books = self.jobs[h]["libros"]
                if book["md5"] not in books:
                    books[book["md5"]] = {**book, "estado": "esperando", "regalo": True}
                    added += 1
        if added:
            self.log(f"{added} libro(s) más venían completos en esas piezas: van a la carpeta «Extras».")
            self.applied.discard(h)
        return bool(added)

    def _loop(self):
        last_resume = time.time()
        while self.alive:
            for a in self.ses.pop_alerts():
                try:
                    if isinstance(a, lt.save_resume_data_alert):
                        self._write_resume(a)
                        self._readd(str(a.handle.info_hashes().v1).lower())
                    elif isinstance(a, lt.metadata_received_alert):
                        self.applied.discard(str(a.handle.info_hashes().v1).lower())
                    elif isinstance(a, lt.torrent_finished_alert):  # it has everything asked for: write it down
                        self.to_save.add(str(a.handle.info_hashes().v1).lower())
                    elif isinstance(a, lt.file_renamed_alert):
                        self._renamed(a)
                    elif isinstance(a, lt.file_rename_failed_alert):
                        self.log(f"  no pude renombrar {self._short(str(a.handle.info_hashes().v1).lower())}: "
                                      f"error {a.error.value()}")
                        self._renamed(a, failed=True)
                    elif isinstance(a, lt.file_error_alert):
                        n = a.error.value()
                        self.disk_reasons[str(a.handle.info_hashes().v1).lower()] = REASONS.get(n, f"error de disco {n}")
                except Exception:  # noqa: BLE001 - the torrent was removed, or the disk of data/ failed
                    continue
            try:
                self._check()
                if self.dirty and time.time() - self.last_save > 10:
                    self._save()
            except Exception as e:  # noqa: BLE001
                self.log(f"motor de piezas: {e}")
            # what changed is written down right away (if the power goes off, it goes on from there) and the rest every minute
            for h in list(self.to_save):
                self.to_save.discard(h)
                hd = self.handles.get(h)
                if hd and hd.is_valid():
                    hd.save_resume_data(lt.torrent_handle.save_info_dict)
            if time.time() - last_resume > 60:
                self.save_resume()
                last_resume = time.time()
            self.ses.wait_for_alert(50 if self.hurry else 2000)
            self.hurry = False

    def _write_resume(self, a):
        h = str(a.handle.info_hashes().v1).lower()
        if h not in self.jobs:
            return
        path = os.path.join(self.resume_dir, h + ".fastresume")
        with open(path + ".tmp", "wb") as fh:
            fh.write(lt.write_resume_data_buf(a.params))
        os.replace(path + ".tmp", path)

    def _readd(self, h):
        """With its state just saved: take it out of the session and put it back, without touching its files."""
        with self.lock:
            if h not in self.readd or h not in self.handles:
                return
            self.readd.discard(h)
            st = self.handles[h].status()
            if st.num_peers or st.is_finished:  # it already found somebody: not needed
                return
            self.applied.discard(h)
            self.ses.remove_torrent(self.handles.pop(h))
            self._add_handle(h)

    def save_resume(self):
        """Asks to save the state of the ones that changed; returns how many (each one answers with an alert)."""
        n = 0
        for hd in list(self.handles.values()):
            if hd.is_valid() and hd.status().has_metadata and hd.need_save_resume_data():
                hd.save_resume_data(lt.torrent_handle.save_info_dict)
                n += 1
        return n

    def close(self):
        self.alive = False
        self.thread.join(5)
        self._save()
        self.ses.pause()
        n, limit = self.save_resume(), time.time() + 10
        while n > 0 and time.time() < limit:
            self.ses.wait_for_alert(500)
            for a in self.ses.pop_alerts():
                if isinstance(a, lt.save_resume_data_alert):
                    self._write_resume(a)
                    n -= 1
                elif isinstance(a, lt.save_resume_data_failed_alert):
                    n -= 1

    # ------------------------------------------------------------------ for the page
    def status(self):
        out, uploaded_total = [], 0
        with self.lock:
            for h, t in self.jobs.items():
                hd = self.handles.get(h)
                st = hd.status() if hd and hd.is_valid() else None
                # for a moment after the file list arrives, and before _apply chooses, libtorrent counts the
                # whole torrent as wanted. Nothing is requested yet, so do not show "0 B of 115 GB"
                choosing = bool(st and st.has_metadata and h not in self.applied and not t.get("todo"))
                books = [book for book in t["libros"].values() if book["estado"] != "borrado"]
                loose = self.is_loose(h)
                wanted, ready = self._count_complete(h, t, hd) if loose and st else (0, 0)
                extras = sum(bool(book.get("regalo")) for book in books) + \
                    sum(bool(a.get("extra")) and a["estado"] != "borrado" for a in (t.get("archivos") or {}).values())
                uploaded_total += st.all_time_upload if st else 0
                out.append({
                    "btih": h, "ruta": t["ruta"],
                    "checking": bool(st and st.state in (lt.torrent_status.checking_files, lt.torrent_status.checking_resume_data)),
                    "metadatos": bool(st and st.has_metadata), "empieza": bool(st and (choosing or not st.has_metadata)),
                    "tipo": "completo" if t.get("todo") else "archivos" if loose else "paquete",
                    "donado": bool(t.get("donado")), "extras": extras, "conserva": self._keeps_files(t),
                    "fallo": (self.faults.get(h) or {}).get("motivo") or "",
                    "libros": len(books) + wanted, "listos": sum(book["estado"] == "listo" for book in books) + ready,
                    "bloques_donados": len(t.get("rangos") or {}),
                    "errores": sum(book["estado"] == "error" for book in books),
                    "progreso": round(st.progress * 100, 1) if st else 0,
                    "bajada": st.download_rate if st else 0, "subida": st.upload_rate if st else 0,
                    "subido_total": st.all_time_upload if st else 0,
                    "seeds": st.num_seeds if st else 0, "pares": st.num_peers if st else 0,
                    # what is really downloaded: the pieces that hold your books (not the package)
                    "quiero_bytes": st.total_wanted if st and not choosing else 0,
                    "tengo_bytes": st.total_wanted_done if st else 0,
                    "paquete_bytes": st.total if st and st.has_metadata else 0,
                    "detalle": [{k: v for k, v in book.items() if not k.startswith("_")} for book in books[:200]],
                })
        return {"torrents": out, "subido_total": uploaded_total, "sin_libro": sorted(self.not_found)}

    def ready_books(self):
        with self.lock:
            return [book for t in self.jobs.values() for book in t["libros"].values()
                    if book["estado"] == "listo" and book.get("ruta_local")]
