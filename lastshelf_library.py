# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge los archivos locales que se muestran en Mis libros."""

import contextlib
import os

import lastshelf_nucleo as fa


LEIBLES = {"epub", "pdf", "mobi", "azw", "azw3", "djvu", "djv", "fb2", "cbz", "cbr", "cb7", "txt", "rtf",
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


def de_carpetas(carpetas, ya, avisos, maximo=200_000):
    """Libros sueltos en las carpetas que el usuario añadió (su biblioteca de siempre)."""
    libros = []
    for carpeta in carpetas:
        if not os.path.isdir(carpeta):
            avisos.append(f"No encuentro la carpeta {carpeta}")
            continue
        pendientes = [os.path.normpath(carpeta)]
        while pendientes:
            try:
                entradas = list(os.scandir(pendientes.pop()))
            except OSError:
                continue
            for e in entradas:
                n = e.name
                try:
                    if e.is_dir(follow_symlinks=False):
                        pendientes.append(e.path)
                        continue
                    if n.rsplit(".", 1)[-1].lower() not in LEIBLES or n.startswith(".") or e.path in ya:
                        continue
                    st = e.stat()  # en Windows ya viene con la lista: no cuesta otra lectura
                except OSError:
                    continue
                ya.add(e.path)
                libros.append({"clave": fa.clave_de(n), "archivo": n, "ruta": e.path, "origen": "carpeta",
                               "carpeta": carpeta, "tamano": st.st_size, "progreso": 1, "existe": True,
                               "_st": (st.st_size, st.st_mtime)})
                if len(libros) >= maximo:
                    avisos.append(f"Hay más de {maximo:,} archivos en tus carpetas; muestro los primeros.")
                    return libros
    return libros


def de_motor(m):
    """Libros que bajó el motor propio: de dentro de paquetes, sueltos y de torrents completos."""
    if m is None:
        return []
    out = []
    for lb in m.libros_listos():
        r = lb["ruta_local"]
        out.append({"clave": lb["md5"], "archivo": os.path.basename(r), "ruta": os.path.normpath(r),
                    "origen": "piezas", "extra": bool(lb.get("regalo")), "tamano": lb.get("tam") or 0,
                    "progreso": 1, "existe": os.path.exists(r)})
    for a in m.archivos():
        out.append({"clave": a["clave"], "archivo": os.path.basename(a["ruta"]), "ruta": a["ruta"],
                    "origen": "donado" if a["donado"] else "motor", "hash": a["btih"], "indice": a["indice"],
                    "nombre_torrent": a["nombre"], "tamano": a["tam"], "progreso": a["progreso"],
                    "existe": os.path.exists(a["ruta"]), "torrent": a["torrent"],
                    "estado": "uploading" if a["progreso"] >= 1 else "downloading", "subido": a["subido"], "extra": a["extra"]})
    return out
