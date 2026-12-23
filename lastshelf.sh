#!/bin/sh
# Opens The Last Shelf (Linux / macOS). On macOS you can rename it to lastshelf.command to open it with a double click.
# The first run puts libtorrent in a private folder (.venv) next to the app, so nothing is installed system-wide.
cd "$(dirname "$0")" || exit 1

has_lt() { "$1" -c "import libtorrent" >/dev/null 2>&1; }
new_enough() { "$1" -c "import sys; sys.exit(sys.version_info < (3, 9))" >/dev/null 2>&1; }

# certifi: the list of web certificates. The Python of python.org on macOS comes without one and cannot open any https
certs() { "$1" -c "import certifi" >/dev/null 2>&1 || "$1" -m pip install -q --disable-pip-version-check certifi >/dev/null 2>&1; }

if has_lt .venv/bin/python; then certs .venv/bin/python; exec .venv/bin/python lastshelf.py "$@"; fi
if has_lt python3; then certs python3; exec python3 lastshelf.py "$@"; fi

found=""
# libtorrent takes a while to support each new Python: if the default one doesn't work, try the others you have
for py in python3 python3.13 python3.12 python3.11 python3.10 python3.9; do
  command -v "$py" >/dev/null 2>&1 && new_enough "$py" || continue
  [ -n "$found" ] || { found="$py"; echo "Installing libtorrent (first run only)..."; }
  rm -rf .venv
  if "$py" -m venv .venv >/dev/null 2>&1 \
     && .venv/bin/python -m pip install -q --disable-pip-version-check --only-binary=:all: libtorrent >/dev/null 2>&1 \
     && has_lt .venv/bin/python; then
    certs .venv/bin/python
    exec .venv/bin/python lastshelf.py "$@"
  fi
  rm -rf .venv
done

if [ -z "$found" ]; then
  echo "Python 3.9 or newer is needed. Install it (for example: sudo apt install python3) or get it from https://www.python.org/downloads/"
  exit 1
fi
echo
echo "Could not install libtorrent with $("$found" --version 2>&1)."
echo "It is ready for Python 3.9 to 3.13. Install one of those and open this again, for example:"
echo "  Fedora / Nobara:  sudo dnf install python3.12"
echo "  Debian / Ubuntu:  sudo apt install python3-venv"
echo "  macOS:            brew install python@3.12"
echo "Opening without it: you can search, but downloading needs libtorrent or qBittorrent."
echo
certs "$found"
exec "$found" lastshelf.py "$@"
