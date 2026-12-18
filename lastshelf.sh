#!/bin/sh
# Abre Last Shelf (Linux / macOS). En macOS también puedes renombrarlo a lastshelf.command para abrirlo con doble clic.
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  python3 -c "import libtorrent" 2>/dev/null || { echo "Installing libtorrent (first run only)..."; python3 -m pip install --user -q libtorrent || echo "Could not install libtorrent: books inside packages won't download."; }
  exec python3 lastshelf.py "$@"
fi
echo "No encuentro python3. Instálalo (por ejemplo: sudo apt install python3, o https://www.python.org/downloads/)."
exit 1
