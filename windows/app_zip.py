"""Writes again LastShelf-app-<runtime>.zip (what the Update button downloads) with the app files that prepare.py does
not know. They cannot be added there: prepare.py is part of the runtime's fingerprint, and changing it would change
LastShelf.exe. When the runtime has to change for another reason, move them to prepare.py.
    python windows/app_zip.py build
"""
import hashlib
import json
import os
import re
import sys

import prepare

MORE = ("share_mine.py", "lastshelf_library.py", "lastshelf_plans.py", "lastshelf_reader.py")


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "build")
    name = next(f for f in os.listdir(out) if re.fullmatch(r"LastShelf-app-[0-9a-f]{12}\.zip", f))
    runtime = name[-16:-4]
    app = [(os.path.basename(f), prepare.read(os.path.join(prepare.REPO, f))) for f in prepare.APP + MORE]
    version = re.search(rb'^VERSION = "(\d+\.\d+\.\d+)"', dict(app)["lastshelf.py"], re.M).group(1).decode("ascii")
    app.append(("app.json", json.dumps({"version": version, "runtime": runtime, "files": {
        n: hashlib.sha256(d).hexdigest() for n, d in app}}, indent=1).encode("ascii")))
    with open(os.path.join(out, name), "wb") as fh:
        fh.write(prepare.pack(app))
    print(name, version, len(app), "files")


if __name__ == "__main__":
    main()
