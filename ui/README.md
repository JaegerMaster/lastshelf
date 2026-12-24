# Desktop interface

The desktop app is one page, split into files by feature so each part is easy to find and change.
`index.html` is the shell. When the app starts, `pagina_ui()` in `lastshelf.py` replaces every
`<!-- include: name -->` line with that file, so the browser still gets a single page. There is no
build step: edit a file and reload.

All the scripts run in that one page and share its helpers and state. A change to `shared.js`,
`translations.js` or the shape of an API response reaches every feature, so check the other pages too.

## Where things live

| Area | UI files | Python |
| --- | --- | --- |
| Search and book details | `search.*`, `book.*`, `community.js` | Search, book, and community routes in `lastshelf.py` |
| Rules | `rules.*` | Lists and rules routes in `lastshelf.py` |
| Downloads, your lists, donating and plans | `download.*` | `lastshelf_plans.py` for plan calculation, continuation and per-book sources, `lastshelf.py` for engine selection, dispatch and `/api/transfer` |
| My Books | `library.*` | `lastshelf_library.py` for local inventory, `lastshelf.py` for qBittorrent, catalog data, and refreshes |
| Reader | `reader.*` | `lastshelf_reader.py` for book content, `lastshelf.py` for file lookup and response headers |
| Settings and sharing | `settings.*`, `keeping.*`, `account.js` | Settings, community, and sharing routes in `lastshelf.py` |
| Shared desktop UI | `index.html` (with the SVG icon sprite), `shared.js` (icons, section headers, sortable tables, status labels, callouts and the in-app dialogs), `startup.js`, `base.css`, `components.css`, `kit.css`, `theme.css`, `translations.js` | `pagina_ui()` in `lastshelf.py` |

Route aliases (English and Spanish API paths) are in `lastshelf.py`. The Windows build, the source
archive and the Docker image package the whole `` folder.

## Trying a change

Run `python3 lastshelf.py --no-browser` and open http://127.0.0.1:8765/. To keep your own lists and
settings out of it, set `LASTSHELF_DATA` to an empty temporary folder first.

`python3 -m unittest discover -s tests` checks that the page assembles and, with Node installed, that
the JavaScript parses. See [CONTRIBUTING.md](../CONTRIBUTING.md) for the rest.
