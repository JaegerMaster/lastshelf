# SPDX-License-Identifier: AGPL-3.0-or-later
"""Collects the local files shown in My books."""

import contextlib
import os
import shutil

import lastshelf_nucleo as core


READABLE = {"epub", "pdf", "mobi", "azw", "azw3", "djvu", "djv", "fb2", "cbz", "cbr", "cb7", "txt", "rtf",
           "doc", "docx", "odt", "chm", "lit", "htm", "html", "kfx", "pdb", "lrf", "zip", "rar", "7z"}


def stat_by_folder():
    """(size, mtime) of many files, or None if missing: each folder is read once. On a network drive
    asking file by file for tens of thousands of books takes minutes."""
    seen = {}
    fold = (lambda x: x.lower()) if os.name == "nt" else (lambda x: x)

    def stat(path):
        folder, name = os.path.split(path)
        entries = seen.get(folder)
        if entries is None:
            entries = {}
            try:
                with os.scandir(folder) as it:
                    for e in it:
                        with contextlib.suppress(OSError):
                            if e.is_file():
                                x = e.stat()
                                entries[fold(e.name)] = (x.st_size, x.st_mtime)
            except OSError:
                pass
            seen[folder] = entries
        return entries.get(fold(name))
    return stat


def contains(folder, path):
    """Is the path that folder, or something inside it?"""
    a, b = (os.path.normcase(os.path.realpath(x)) for x in (folder, path))
    try:
        return os.path.commonpath([a, b]) == a
    except ValueError:  # another drive
        return False


def copy_book(source, folder, name):
    """A real copy, never a link: whoever takes it can change or delete it, and the original stays as it is. It gets its
    name when it is whole, so that nobody picks up half a book."""
    base, ext = os.path.splitext(name)
    if os.name == "nt":  # 259 letters with the folder, if Windows was not told to allow more. 14: " (99)" and ".partial"
        base = base[:max(20, 259 - 14 - len(os.path.join(folder, ext)))].rstrip(" .")
    target, k = os.path.join(folder, base + ext), 2
    while os.path.exists(target):
        target, k = os.path.join(folder, f"{base} ({k}){ext}"), k + 1
    partial = target + ".partial"
    try:
        shutil.copyfile(source, partial)
        os.replace(partial, target)
    except OSError:
        with contextlib.suppress(OSError):
            os.remove(partial)
        raise
    return target


def from_folders(folders, known, notices, limit=200_000, skip=""):
    """Loose books in the folders you added (the library you already had), without what is in "skip" (one path or
    several)."""
    books = []
    skip = {os.path.normcase(os.path.normpath(x)) for x in ([skip] if isinstance(skip, str) else skip) if x}
    names = {os.path.basename(x) for x in skip}  # only what has the name of one of those is looked at more closely
    for root in folders:
        if os.path.normcase(os.path.normpath(root)) in skip:
            continue
        if not os.path.isdir(root):
            notices.append(f"Can't find the folder {root}")
            continue
        pending = [os.path.normpath(root)]
        while pending:
            try:
                found = list(os.scandir(pending.pop()))
            except OSError:
                continue
            for e in found:
                n = e.name
                try:
                    if e.is_dir(follow_symlinks=False):
                        if n.lower() not in names or os.path.normcase(e.path) not in skip:
                            pending.append(e.path)
                        continue
                    if n.rsplit(".", 1)[-1].lower() not in READABLE or n.startswith(".") or e.path in known \
                            or n.lower() in names and os.path.normcase(e.path) in skip:
                        continue
                    st = e.stat()  # on Windows it comes with the listing: no extra read
                except OSError:
                    continue
                known.add(e.path)
                books.append({"clave": core.key_of(n), "archivo": n, "ruta": e.path, "origen": "carpeta",
                               "carpeta": root, "tamano": st.st_size, "progreso": 1, "existe": True,
                               "_st": (st.st_size, st.st_mtime)})
                if len(books) >= limit:
                    notices.append(f"There are more than {limit:,} files in your folders; showing the first ones.")
                    return books
    return books


def from_engine(m, whole=None):
    """Books downloaded by the built-in engine: from inside packages and loose. The torrents you share whole go to the
    list "whole", one entry each."""
    if m is None:
        return []
    out = []
    for lb in m.ready_books():
        r = lb["ruta_local"]
        out.append({"clave": lb["md5"], "archivo": os.path.basename(r), "ruta": os.path.normpath(r),
                    "origen": "piezas", "extra": bool(lb.get("regalo")), "tamano": lb.get("tam") or 0,
                    "progreso": 1, "existe": os.path.exists(r)})
    if whole is not None:
        whole += m.whole()
    for a in m.files():
        out.append({"clave": a["clave"], "archivo": os.path.basename(a["ruta"]), "ruta": a["ruta"],
                    "origen": "motor", "hash": a["btih"], "indice": a["indice"],
                    "nombre_torrent": a["nombre"], "tamano": a["tam"], "progreso": a["progreso"],
                    "existe": os.path.exists(a["ruta"]), "torrent": a["torrent"],
                    "estado": "uploading" if a["progreso"] >= 1 else "downloading", "subido": a["subido"], "extra": a["extra"]})
    return out
