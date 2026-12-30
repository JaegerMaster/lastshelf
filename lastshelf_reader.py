# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finds out the format of a book and prepares its content for the reader."""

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
IMAGES = ("jpg", "jpeg", "png", "gif", "webp")
MAX_PART = 100 * 1024 ** 2  # nothing that is shown from inside a book is this big


def zip_start(z, name, limit):
    """The first bytes of a file inside a zip. A book of 1 MB can carry a file that takes 1 GB when it is opened, so
    it is never read whole just to look at its beginning."""
    with z.open(name) as fh:
        return fh.read(limit)


def zip_part(z, name):
    """A whole file inside a zip, if it has a reasonable size."""
    data = zip_start(z, name, MAX_PART + 1)
    if len(data) > MAX_PART:
        raise ValueError(f"{name}: too big to be part of a book")
    return data


def real_type(path):
    """The format of a file by its extension or, if it has none (libgen names them by md5), by its content."""
    base = os.path.basename(path)
    ext = base.rsplit(".", 1)[-1].lower() if "." in base else ""
    if ext in ("jpg", "jpeg", "png", "gif", "webp"):
        return "imagen"
    if ext in ("htm", "html", "xhtml"):
        return "html"
    if ext in ("pdf", "txt", "epub", "cbz", "fb2"):
        return ext
    try:
        with open(path, "rb") as fh:
            head = fh.read(512)
    except OSError:
        return "otro"
    if head.startswith(b"%PDF"):
        return "pdf"
    if head[:3] == b"\xff\xd8\xff" or head.startswith(b"\x89PNG") or head[:4] in (b"GIF8",) or head[8:12] == b"WEBP":
        return "imagen"
    if head.startswith(b"PK"):
        if b"mimetypeapplication/epub+zip" in head:
            return "epub"
        try:
            with zipfile.ZipFile(path) as z:
                names = z.namelist()
            if "META-INF/container.xml" in names:
                return "epub"
            if names and sum(n.rsplit(".", 1)[-1].lower() in IMAGES for n in names) >= len(names) * 0.6:
                return "cbz"
        except (zipfile.BadZipFile, OSError):
            pass
        return "otro"
    if b"<FictionBook" in head:
        return "fb2"
    if head.lstrip()[:15].lower().startswith((b"<!doctype html", b"<html")):
        return "html"
    return "otro"


def fb2_to_html(data):
    """FB2 (XML) to a simple HTML page to read it."""
    root = ET.fromstring(data)
    parts = []

    def text(e):
        return html.escape("".join(e.itertext()).strip())
    for e in root.iter():
        tag = e.tag.rsplit("}", 1)[-1]
        if tag == "title":
            parts.append(f"<h2>{text(e)}</h2>")
        elif tag == "p" and e is not None:
            parts.append(f"<p>{text(e)}</p>")
        elif tag == "empty-line":
            parts.append("<br>")
    return ("<!doctype html><meta charset=utf-8><style>body{max-width:46em;margin:auto;padding:1.2em;"
            "line-height:1.6;font-family:Georgia,serif}</style>" + "".join(parts)).encode("utf-8")


def reader_info(path):
    """Which reader to use and, for EPUB/CBZ, the list of chapters or pages."""
    ext = real_type(path)
    if ext in ("pdf", "txt", "imagen", "html", "fb2"):
        return {"tipo": ext}
    if ext == "epub":
        with zipfile.ZipFile(path) as z:
            container = ET.fromstring(zip_part(z, "META-INF/container.xml"))
            opf = next(e.get("full-path") for e in container.iter() if e.tag.endswith("rootfile"))
            root = ET.fromstring(zip_part(z, opf))
            base = posixpath.dirname(opf)
            manifest = {e.get("id"): e.get("href") for e in root.iter() if e.tag.endswith("}item") or e.tag == "item"}
            chapters = []
            for e in root.iter():
                if e.tag.endswith("itemref") and e.get("idref") in manifest:
                    chapters.append(posixpath.normpath(posixpath.join(base, urllib.parse.unquote(manifest[e.get("idref")]))))
        return {"tipo": "epub", "capitulos": chapters}
    if ext == "cbz":
        with zipfile.ZipFile(path) as z:
            pages = sorted((n for n in z.namelist() if n.rsplit(".", 1)[-1].lower() in IMAGES), key=lambda n: [
                int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", n)])
        return {"tipo": "cbz", "paginas": pages}
    return {"tipo": "otro"}


def book_part(path, inner, font_size=100, dark=False):
    """A file from inside an EPUB/CBZ. HTML gets some style added (font size, dark mode)."""
    with zipfile.ZipFile(path) as z:
        try:
            data = zip_part(z, inner)
        except KeyError:
            return None, None
    ext = inner.rsplit(".", 1)[-1].lower()
    kind = MIME.get(ext, "application/octet-stream")
    if ext in ("html", "htm", "xhtml"):
        # zoom, not the font size of the page: many books give their own in points, and then A+ did nothing
        style = (f"<style>body{{zoom:{int(font_size) / 100};max-width:46em;margin:0 auto !important;"
                  "padding:1.2em 1.4em !important;line-height:1.6 !important;font-family:Georgia,'Times New Roman',serif}"
                  "img,svg{max-width:100% !important;height:auto !important}"
                  + ("html,body{background:#15171c !important;color:#dcdcdc !important}a{color:#8ab4f8 !important}"
                     "*{background-color:transparent !important;color:inherit !important}" if dark else "") + "</style>")
        text = data.decode("utf-8", "replace")
        # without a head, inside the body: before the page itself, a strict XHTML one would be an error
        m = re.search(r"(?=</head\s*>)", text, re.I) or re.search(r"<body\b[^>]*>", text, re.I)
        text = text[:m.end()] + style + text[m.end():] if m else style + text
        data = text.encode("utf-8")
        kind += "; charset=utf-8"
    return data, kind
