"""First file that LastShelf.exe runs (see launcher.c). It opens the app: the one that came inside the exe, or a newer
one that you installed with the Update button.

An update is only the app's own files (the .py files and ui.html), so LastShelf.exe itself seldom changes:
    %LOCALAPPDATA%\\TheLastShelf\\app\\<version>-<hash>    what the exe carries: Python, libtorrent and the app
    %LOCALAPPDATA%\\TheLastShelf\\updates\\<version>       newer app files, made for this same Python and libtorrent
If an update is damaged or does not open, the app that came inside the exe is used.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time

BUILT_IN = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.dirname(BUILT_IN)
HOME = os.path.dirname(os.path.dirname(FOLDER))
UPDATES = os.path.join(HOME, "updates")
LOG = os.path.join(HOME, "last-run.log")
KEEP = []  # files left open on purpose: Windows does not let another copy remove a folder that is in use


def read(p):
    with open(p, "rb") as fh:
        return fh.read()


def number(v):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(v))
    return tuple(map(int, m.groups())) if m else (0, 0, 0)


def updates(runtime, own):
    """The installed updates that are newer than the app in the exe, whole, and made for this runtime. Newest first."""
    good = []
    for d in os.listdir(UPDATES) if os.path.isdir(UPDATES) else ():
        p = os.path.join(UPDATES, d)
        try:
            info = json.loads(read(os.path.join(p, "app.json")))
            if info["runtime"] == runtime and number(info["version"]) > own and not os.path.exists(os.path.join(p, "failed")) \
                    and all(hashlib.sha256(read(os.path.join(p, f))).hexdigest() == h for f, h in info["files"].items()):
                good.append((number(info["version"]), p))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    return [p for _, p in sorted(good, reverse=True)]


def failed(p):
    try:
        open(os.path.join(p, "failed"), "w").close()
    except OSError:
        pass


def remove(p):
    """Only if no other copy is using it: a folder with open files cannot be renamed."""
    try:
        if not p.endswith(".old"):
            shutil.rmtree(p + ".old", ignore_errors=True)
            os.rename(p, p + ".old")
            p += ".old"
        shutil.rmtree(p)
    except OSError:
        pass


def remove_older(current):
    """What previous versions left: older exes next to this one, and updates older than the app that is open."""
    time.sleep(20)  # after an update, the previous copy is still closing
    base = os.path.dirname(FOLDER)
    for d in os.listdir(base):
        p = os.path.join(base, d)
        try:
            if os.path.isfile(os.path.join(p, "app", "start.py")) and not os.path.samefile(p, FOLDER) \
                    and os.path.getmtime(p) <= os.path.getmtime(FOLDER):
                remove(p)
        except OSError:
            pass
    for d in os.listdir(UPDATES) if os.path.isdir(UPDATES) else ():
        if re.fullmatch(r"\d+\.\d+\.\d+(\.old)?", d) and (d.endswith(".old") or number(d) < current):
            remove(os.path.join(UPDATES, d))


def message(text):
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, text[-1500:], "The Last Shelf", 0x10)


def output():
    """There is no window: what the app prints goes to a file."""
    if sys.stdout is None or sys.stderr is None:
        try:
            big = os.path.exists(LOG) and os.path.getsize(LOG) > 1024 ** 2
            sys.stdout = sys.stderr = open(LOG, "w" if big else "a", encoding="utf-8", errors="replace", buffering=1)
            print(time.strftime("--- %Y-%m-%d %H:%M:%S"), os.getpid())
        except OSError:
            sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")


def load(own):
    """Imports the newest app that opens. Returns the module and its folder."""
    names = {f[:-3] for f in os.listdir(BUILT_IN) if f.endswith(".py")}
    for p in updates(sys.lastshelf_runtime, own) + [BUILT_IN]:
        sys.path.insert(0, p)
        sys.lastshelf_built_in = p == BUILT_IN
        try:
            import lastshelf
            if p != BUILT_IN:
                KEEP.append(open(os.path.join(p, "app.json"), "rb"))
            return lastshelf, p
        except Exception:
            if p == BUILT_IN:
                raise
            import traceback
            traceback.print_exc()
            failed(p)
            sys.path[:] = [x for x in sys.path if x != p]
            for m in [m for m in sys.modules if m in names]:
                del sys.modules[m]


def main():
    output()
    sys.frozen = True  # so the app knows it is LastShelf.exe: your data goes next to it, and it can update itself
    KEEP.append(open(os.path.join(BUILT_IN, "app.json"), "rb"))
    own = json.load(KEEP[0])
    sys.lastshelf_runtime, sys.lastshelf_updates, sys.lastshelf_folder = own["runtime"], UPDATES, FOLDER
    folder, start = BUILT_IN, time.monotonic()
    try:
        app, folder = load(number(own["version"]))
        threading.Thread(target=remove_older, args=(number(app.VERSION),), daemon=True).start()
        start = time.monotonic()
        app.main()
    except SystemExit as e:
        if isinstance(e.code, str):
            message(e.code)
            sys.exit(1)
        raise
    except Exception:
        import traceback
        traceback.print_exc()
        again = ""
        if folder != BUILT_IN and time.monotonic() - start < 30:
            failed(folder)  # the next time, the app that came inside the exe
            again = "Open it again: it will use the previous version.\n\n"
        message("The Last Shelf closed because of an error.\n\n" + again + traceback.format_exc()[-1200:])
        sys.exit(1)


main()
