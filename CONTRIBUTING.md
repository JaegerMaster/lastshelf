# Helping The Last Shelf

Thank you for wanting to help! There's work for every kind of person. *(En español: [CONTRIBUIR.md](CONTRIBUIR.md).)*

## Without coding

- **Seed.** Keep The Last Shelf (or qBittorrent) open: every book you hold is one more copy in the world.
- **Donate space** (Downloads tab): fill a few GB with whole torrents that have the fewest seeders.
- **Adopt** the suggestions of nearly dead torrents, and join the [guardians board](https://thelastshelf.org/guardians/).
- **Flag bad files.** On any book page, report files that won't open, aren't the book they claim, or have wrong details.
- **Test and tell us:** if something breaks, open an issue with what you did, what you expected and what happened.
  Paste the log, but **remove personal paths and user names first**.
- **Explain:** guides, videos and answers in the [community](https://thelastshelf.org/community/).

## Translating

The interface translation dictionary `TXT` lives in `ui/translations.js`.

1. Copy the `es: { … }` block (and the `Object.assign(TXT.es, …)` and `TXT.es[...]` lines after it) under your
   language code, for example `fr`.
2. Translate only the values, never the keys or the `{variables}`.
3. Add the language to `LOCALES` in `ui/translations.js` and to the `#idioma` selector in `ui/index.html`.
4. Open The Last Shelf, pick your language and check nothing overflows.

The website is in `sitio/`. Each page is a folder with `index.html`, `index.css`, `index.js` and `texts.js`, the texts in
every language (English can also be in the HTML). `sitio/site.css` and `sitio/site.js` are shared by every page, and
`site.js` has the texts of the header and footer. To add a language, add it in all of them and in the menu in `site.js`.

## Coding

- The app is **Python with only the standard library** (plus `libtorrent` for the piece engine) and **a single page**
  (`ui/index.html`, JavaScript with no dependencies and no build step). Let's keep it that easy to install.
- Files:
  - `lastshelf.py`: the local app (web server on 127.0.0.1, lists, reader, piece engine, qBittorrent, community).
  - `lastshelf_nucleo.py`: talking to qBittorrent, applying plans, rules, inventory.
  - `lastshelf_library.py`: collects My Books entries from local folders and the built-in download engine.
  - `lastshelf_reader.py`: detects book formats and prepares content for the reader.
  - `motor_piezas.py`: fetching single books from inside .tar/.zip packages, piece by piece.
  - `lastshelf_plans.py`: builds plans with the catalog and tracks multipart downloads.
  - `ui/`: desktop markup, styles, and JavaScript by feature. See [the file map](ui/README.md).
  - `.forgejo/workflows/build.yml`: the public build of the Windows exe, the command-line package and the Docker image.
- Run `python3 -m unittest discover -s tests` for the local checks. With Node installed, it also checks the assembled
  JavaScript. Use a live qBittorrent or libtorrent instance when changing its integration.
- No trackers, analytics or third-party services in the interface. Covers go through the local proxy.
- Security: nothing inside a book may ever run code (the reader uses `sandbox` iframes and CSP). If you find a security
  bug, report it privately to **thelastshelf@qrypty.com**, not in a public issue.

## House rules

- The Last Shelf is **independent**: don't speak for Anna's Archive or any library, and don't use their logos.
- Respect first. Never share anyone's personal data.
- By contributing you agree that your work is published under the project's **AGPL-3.0** license.
