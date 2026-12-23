"""Gathers what LastShelf.exe carries. Run it with the Python for Windows (or Wine) that goes inside, which needs
libtorrent and certifi installed:
    python windows/prepare.py build
It leaves in that folder:
    program.zip, program.id, launcher.rc    ready for windres and gcc (see build.yml)
    LastShelf-app-<runtime>.zip             only the app's files: what the Update button downloads
<runtime> is a fingerprint of everything else (Python, libtorrent, certifi and the files of this folder). While it does
not change, LastShelf.exe does not need to change either: the same exe updates its app.
The Python files are copied as they come, with the signature of the Python Software Foundation, and laid out like
python.org's own "embeddable package". The app's files are copied as they are in the repository.
"""
import hashlib
import io
import json
import importlib._bootstrap_external as boot
import importlib.util
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
APP = ("lastshelf.py", "lastshelf_nucleo.py", "motor_piezas.py", "ui.html", "LICENSE", "windows/tray.py")
LAUNCHER = ("launcher.c", "launcher.manifest", "start.py", "prepare.py")
ROOT = ("python3.dll", "python312.dll", "vcruntime140.dll", "vcruntime140_1.dll")
SKIP_LIB = {"__pycache__", "site-packages", "test", "tests", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3",
            "msilib", "pydoc_data", "curses", "venv", "unittest", "__phello__"}
SKIP_DLL = re.compile(r"^(_test|_ctypes_test|_tkinter|tcl|tk|zlib1|_msi|winsound|xx)", re.I)
RC = r"""#include <windows.h>
1 ICON "{icon}"
1 RT_MANIFEST "{manifest}"
PROGRAM RCDATA "program.zip"
PROGRAMID RCDATA "program.id"
1 VERSIONINFO
FILEVERSION {commas},0
PRODUCTVERSION {commas},0
FILEOS VOS_NT_WINDOWS32
FILETYPE VFT_APP
BEGIN
  BLOCK "StringFileInfo"
  BEGIN
    BLOCK "040904b0"
    BEGIN
      VALUE "CompanyName", "The Last Shelf"
      VALUE "FileDescription", "The Last Shelf"
      VALUE "FileVersion", "{version}"
      VALUE "InternalName", "LastShelf"
      VALUE "LegalCopyright", "AGPL-3.0. Source: git.thelastshelf.org/thelastshelf/lastshelf"
      VALUE "OriginalFilename", "LastShelf.exe"
      VALUE "ProductName", "The Last Shelf"
      VALUE "ProductVersion", "{version}"
    END
  END
  BLOCK "VarFileInfo"
  BEGIN
    VALUE "Translation", 0x409, 1200
  END
END
"""


def read(p):
    with open(p, "rb") as fh:
        return fh.read()


def walk(folder, skip=()):
    for base, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in skip and d != "__pycache__")
        for f in sorted(files):
            p = os.path.join(base, f)
            yield p, os.path.relpath(p, folder).replace(os.sep, "/")


def pack(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in files:
            i = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))  # fixed date: same source, same file
            i.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(i, data)
    return out.getvalue()


def standard_library(lib):
    for p, rel in walk(lib, SKIP_LIB):
        if rel.endswith(".py"):
            src = read(p)
            code = compile(src, rel, "exec", dont_inherit=True, optimize=0)
            yield rel + "c", bytes(boot._code_to_hash_pyc(code, importlib.util.source_hash(src), False))


def fingerprint(files):
    h = hashlib.sha256()
    for name, data in sorted(files):
        h.update(f"{name} {hashlib.sha256(data).hexdigest()}\n".encode("utf-8"))
    return h.hexdigest()[:12]


def main():
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12):
        sys.exit("Run it with Python 3.12 for Windows: its libraries are the ones that go inside.")
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "build")
    os.makedirs(out, exist_ok=True)
    version = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"', read(os.path.join(REPO, "lastshelf.py")).decode("utf-8"), re.M).group(1)
    py = sys.base_prefix
    files = [(f, read(os.path.join(py, f))) for f in ROOT]
    for f in sorted(os.listdir(os.path.join(py, "DLLs"))):
        if f.lower().endswith((".pyd", ".dll")) and not SKIP_DLL.search(f):
            files.append((f, read(os.path.join(py, "DLLs", f))))
    files.append(("python312._pth", b"python312.zip\n.\n"))
    files.append(("python-LICENSE.txt", read(os.path.join(py, "LICENSE.txt"))))
    import certifi
    import libtorrent
    for m in (certifi, libtorrent):
        folder = os.path.dirname(os.path.abspath(m.__file__))
        files += [(f"{os.path.basename(folder)}/{rel}", read(p)) for p, rel in walk(folder)]
    lib = os.path.join(py, "Lib")
    runtime = fingerprint(files + [("Lib/" + rel, read(p)) for p, rel in walk(lib, SKIP_LIB) if rel.endswith(".py")]
                          + [("windows/" + f, read(os.path.join(HERE, f))) for f in LAUNCHER]
                          + [("icon", read(os.path.join(REPO, "assets", "lastshelf.ico")))])
    app = [(os.path.basename(f), read(os.path.join(REPO, f))) for f in APP]
    app.append(("app.json", json.dumps({"version": version, "runtime": runtime, "files": {
        n: hashlib.sha256(d).hexdigest() for n, d in app}}, indent=1).encode("ascii")))
    files.append(("python312.zip", pack(standard_library(lib))))
    files += [("app/" + n, d) for n, d in app]
    files.append(("app/start.py", read(os.path.join(HERE, "start.py"))))
    data = pack(files)
    ident = f"{version}-{hashlib.sha256(data).hexdigest()[:12]}"
    rc = RC.replace("{version}", version).replace("{commas}", version.replace(".", ","))
    rc = rc.replace("{icon}", os.path.join(REPO, "assets", "lastshelf.ico").replace(os.sep, "/").partition(":")[2])
    rc = rc.replace("{manifest}", os.path.join(HERE, "launcher.manifest").replace(os.sep, "/").partition(":")[2])
    for name, content in ((f"LastShelf-app-{runtime}.zip", pack(app)), ("program.zip", data), ("program.id", ident.encode("ascii")), ("launcher.rc", rc.encode("ascii"))):
        with open(os.path.join(out, name), "wb") as fh:
            fh.write(content)
    print(ident, "runtime", runtime, len(files), "files,", len(data), "bytes, Python", sys.version.split()[0])


if __name__ == "__main__":
    main()
