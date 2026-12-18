<p align="center"><img src="assets/logo.svg" width="96" alt=""></p>

<h1 align="center">The Last Shelf</h1>

<p align="center"><b>Keep what you read. Share what you keep.</b></p>

<p align="center">
  <a href="LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-blue"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-3776ab">
  <img alt="Windows · Linux · macOS · Docker" src="https://img.shields.io/badge/runs%20on-Windows%20·%20Linux%20·%20macOS%20·%20Docker-555">
  <img alt="Languages" src="https://img.shields.io/badge/UI-English%20·%20Español%20·%20Português-10b981">
</p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a></p>

---

Search books like in a library, mark what you want, and The Last Shelf downloads **only those
files** from the public book torrents, nothing else. Read them in the built-in reader, and keep
**seeding** them so they never disappear.

The catalog (≈62 million files with full metadata) lives on community servers, so nobody has to
download it. Every person who keeps and shares a book is one more copy that survives:
**the last shelf standing.**

<p align="center"><img src="assets/screenshots/search.jpg" alt="Search" width="860"></p>

> **Independent project.** The Last Shelf is not part of Anna's Archive, Library Genesis, Z-Library,
> Sci-Hub or any other library, and does not speak for them. It hosts no books: it only uses the
> metadata and torrent lists those libraries made public. Everyone downloads and shares over
> BitTorrent at their own responsibility. When seeding, your IP is visible to the swarm, as with
> any torrent.

## Features

- **Pick exactly what you want.** "Want" / "No", "everything by this author", or bulk **rules**
  (type, language, format, series, publisher, year, size…). The plan refreshes when rules change.
- **Only your files.** qBittorrent downloads just the selected files inside each torrent.
- **Books inside giant packages.** Some books only exist inside multi-terabyte `.tar`/`.zip`
  packages. The built-in **piece engine** fetches only the pieces holding your book, extracts it,
  checks its md5 and keeps seeding those pieces. One book from a 3 TB package ≈ 256 MB of traffic.
- **Extras.** Other complete books that came inside those pieces are kept too, with titles and
  covers recovered from the file itself.
- **Help the swarm.** 🌱 *Adopt* suggests books from nearly dead torrents; 💚 *Donate space*
  picks whole torrents with few seeders that fit the disk you want to lend.
- **My books.** Shelf or list view, covers, filters (why you have it, format, state) and a reader
  for EPUB, PDF, CBZ, FB2, TXT, HTML and images. It even recognises files without extensions.
- English, Español and Português; dark mode; your lists and settings stay on your computer.

<table>
  <tr>
    <td><img src="assets/screenshots/library.jpg" alt="My books"></td>
    <td><img src="assets/screenshots/book.jpg" alt="Book page"></td>
  </tr>
  <tr>
    <td align="center">My books</td>
    <td align="center">Book page</td>
  </tr>
</table>

<p align="center"><img src="assets/screenshots/download.jpg" alt="Downloading and seeding" width="860"></p>

## Getting started

You need **qBittorrent 4.5+** (tested with 5.3).

**Windows:** download `LastShelf.exe` from *Releases* and double-click it. No Python needed.

**From source (any OS):** [Python 3.9+](https://www.python.org/downloads/), then double-click
`LastShelf.bat` (Windows) or run `./lastshelf.sh` (Linux/macOS). The first run installs
`libtorrent` by itself. It opens in your browser at http://127.0.0.1:8765.

1. In qBittorrent: Tools → Options → **Web UI** → enable it. You can tick "Bypass authentication
   for clients on localhost".
2. In **Settings**, enter your qBittorrent address and press "Test".
3. **Search** and mark books with "Want", or set **Rules**.
4. **Download** → "Calculate plan" → "Send to qBittorrent".
5. Read and manage everything in **My books**.

### On a server or NAS (Docker)

```sh
cp .env.ejemplo .env      # set your passwords
docker compose up -d      # The Last Shelf + qBittorrent
```

Open `http://YOUR-SERVER:8765`. It asks for the user and password from `.env`.
Without Docker: `python3 lastshelf.py --host 0.0.0.0 --usuario me --clave something-long`.

## The catalog

The catalog is served by the project from several mirrors. In **Settings → Catalog server** you
can list several addresses separated by spaces: if one doesn't answer, the next one is used.

## Known limits

- The catalog comes from the last public metadata dump (2026-02-08). Files added later appear in
  `torrents.json` but without a record.
- Positions for the 33 scihub packages from 2026 are still missing.
- For the piece engine to seed, The Last Shelf must stay open (like qBittorrent).

## Contributing

Translations, testing, code and docs are all welcome. Read [CONTRIBUIR.md](CONTRIBUIR.md)
(Spanish for now; translations of it are a great first contribution).

## Support the project

The Last Shelf is free and always will be. No paywalls, no accounts. If you want to help pay for
servers, use the 💜 **Support** link in the app footer, or just **keep seeding**. That's the most
valuable donation.

## Contact

Questions, press or security reports: **thelastshelf@tutamail.com**

## License

[AGPL-3.0-or-later](LICENSE). You can use, study, change and share it, as long as you share your
changes under the same license.

## Thanks 📚

To **Anna's Archive**, **Library Genesis**, **Z-Library**, **Sci-Hub** and everyone who seeds.
Their work and the data they made public make The Last Shelf possible. We don't speak for them.
