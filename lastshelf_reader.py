# SPDX-License-Identifier: AGPL-3.0-or-later
"""Detecta formatos y prepara el contenido para el lector local."""

import html
import os
import posixpath
import re
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile


MIME = {"html": "text/html", "htm": "text/html", "xhtml": "application/xhtml+xml", "xml": "application/xml",
        "css": "text/css", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif",
        "webp": "image/webp", "svg": "image/svg+xml", "ttf": "font/ttf", "otf": "font/otf", "woff": "font/woff",
        "woff2": "font/woff2", "pdf": "application/pdf", "txt": "text/plain; charset=utf-8", "ncx": "application/xml"}
IMAGENES = ("jpg", "jpeg", "png", "gif", "webp")


def tipo_real(ruta):
    """Formato del archivo por su extensión o, si no tiene (los de libgen se llaman por md5), por su contenido."""
    base = os.path.basename(ruta)
    ext = base.rsplit(".", 1)[-1].lower() if "." in base else ""
    if ext in ("jpg", "jpeg", "png", "gif", "webp"):
        return "imagen"
    if ext in ("htm", "html", "xhtml"):
        return "html"
    if ext in ("pdf", "txt", "epub", "cbz", "fb2"):
        return ext
    try:
        with open(ruta, "rb") as fh:
            cab = fh.read(512)
    except OSError:
        return "otro"
    if cab.startswith(b"%PDF"):
        return "pdf"
    if cab[:3] == b"\xff\xd8\xff" or cab.startswith(b"\x89PNG") or cab[:4] in (b"GIF8",) or cab[8:12] == b"WEBP":
        return "imagen"
    if cab.startswith(b"PK"):
        if b"mimetypeapplication/epub+zip" in cab:
            return "epub"
        try:
            with zipfile.ZipFile(ruta) as z:
                ns = z.namelist()
            if "META-INF/container.xml" in ns:
                return "epub"
            if ns and sum(n.rsplit(".", 1)[-1].lower() in IMAGENES for n in ns) >= len(ns) * 0.6:
                return "cbz"
        except (zipfile.BadZipFile, OSError):
            pass
        return "otro"
    if b"<FictionBook" in cab:
        return "fb2"
    if cab.lstrip()[:15].lower().startswith((b"<!doctype html", b"<html")):
        return "html"
    return "otro"


def fb2_a_html(datos):
    """FB2 (XML) a un HTML sencillo para leerlo."""
    raiz = ET.fromstring(datos)
    partes = []

    def texto(e):
        return html.escape("".join(e.itertext()).strip())
    for e in raiz.iter():
        tag = e.tag.rsplit("}", 1)[-1]
        if tag == "title":
            partes.append(f"<h2>{texto(e)}</h2>")
        elif tag == "p" and e is not None:
            partes.append(f"<p>{texto(e)}</p>")
        elif tag == "empty-line":
            partes.append("<br>")
    return ("<!doctype html><meta charset=utf-8><style>body{max-width:46em;margin:auto;padding:1.2em;"
            "line-height:1.6;font-family:Georgia,serif}</style>" + "".join(partes)).encode("utf-8")


def info_lector(ruta):
    """Qué tipo de lector usar y, para EPUB/CBZ, la lista de capítulos o páginas."""
    ext = tipo_real(ruta)
    if ext in ("pdf", "txt", "imagen", "html", "fb2"):
        return {"tipo": ext}
    if ext == "epub":
        with zipfile.ZipFile(ruta) as z:
            cont = ET.fromstring(z.read("META-INF/container.xml"))
            opf = next(e.get("full-path") for e in cont.iter() if e.tag.endswith("rootfile"))
            raiz = ET.fromstring(z.read(opf))
            base = posixpath.dirname(opf)
            manif = {e.get("id"): e.get("href") for e in raiz.iter() if e.tag.endswith("}item") or e.tag == "item"}
            caps = []
            for e in raiz.iter():
                if e.tag.endswith("itemref") and e.get("idref") in manif:
                    caps.append(posixpath.normpath(posixpath.join(base, urllib.parse.unquote(manif[e.get("idref")]))))
        return {"tipo": "epub", "capitulos": caps}
    if ext == "cbz":
        with zipfile.ZipFile(ruta) as z:
            pags = sorted((n for n in z.namelist() if n.rsplit(".", 1)[-1].lower() in IMAGENES), key=lambda n: [
                int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", n)])
        return {"tipo": "cbz", "paginas": pags}
    return {"tipo": "otro"}


def parte_de_libro(ruta, interno, tam_letra=100, oscuro=False):
    """Un archivo de dentro de un EPUB/CBZ. A los HTML se les añade estilo (tamaño de letra, modo oscuro)."""
    with zipfile.ZipFile(ruta) as z:
        try:
            datos = z.read(interno)
        except KeyError:
            return None, None
    ext = interno.rsplit(".", 1)[-1].lower()
    tipo = MIME.get(ext, "application/octet-stream")
    if ext in ("html", "htm", "xhtml"):
        # zoom, not the font size of the page: many books give their own in points, and then A+ did nothing
        estilo = (f"<style>body{{zoom:{int(tam_letra) / 100};max-width:46em;margin:0 auto !important;"
                  "padding:1.2em 1.4em !important;line-height:1.6 !important;font-family:Georgia,'Times New Roman',serif}"
                  "img,svg{max-width:100% !important;height:auto !important}"
                  + ("html,body{background:#15171c !important;color:#dcdcdc !important}a{color:#8ab4f8 !important}"
                     "*{background-color:transparent !important;color:inherit !important}" if oscuro else "") + "</style>")
        texto = datos.decode("utf-8", "replace")
        m = re.search(r"</head\s*>", texto, re.I)
        texto = texto[:m.start()] + estilo + texto[m.start():] if m else estilo + texto
        datos = texto.encode("utf-8")
        tipo += "; charset=utf-8"
    return datos, tipo
