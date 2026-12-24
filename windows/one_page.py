"""Writes ui.html: the interface of ui/ put together in one page, as the app does when it runs from source.
LastShelf.exe and the Update button expect the app's files flat in one folder, with the page in ui.html, and prepare.py
cannot change without changing LastShelf.exe. Run it before prepare.py and app_zip.py:
    python windows/one_page.py
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from lastshelf import pagina_ui  # noqa: E402

page = pagina_ui()
if b"<!-- include:" in page:
    sys.exit("The page is not complete: check the include lines of ui/index.html")
with open(os.path.join(REPO, "ui.html"), "wb") as fh:
    fh.write(page)
print("ui.html", len(page), "bytes")
