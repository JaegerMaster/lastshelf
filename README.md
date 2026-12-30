<p align="center"><img src="assets/banner.svg" alt="The Last Shelf: keep what you read, share what you keep" width="100%"></p>

<p align="center">
  <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest"><img alt="Latest version" src="https://img.shields.io/gitea/v/release/thelastshelf/lastshelf?gitea_url=https%3A%2F%2Fgit.thelastshelf.org&label=version&color=f59e0b"></a>
  <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/src/branch/main/LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-3b82f6"></a>
  <img alt="Windows · Linux · macOS · Docker" src="https://img.shields.io/badge/runs%20on-Windows%20·%20Linux%20·%20macOS%20·%20Docker-555">
  <img alt="English · Español · Português" src="https://img.shields.io/badge/UI-EN%20·%20ES%20·%20PT-10b981">
</p>

<p align="center">
  <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest"><b>⬇ Download</b></a> ·
  <a href="https://thelastshelf.org"><b>🌐 Website</b></a> ·
  <a href="https://thelastshelf.org/community/"><b>💬 Community</b></a> ·
  <a href="#-support-the-project"><b>💜 Support</b></a>
  <br><sub><b>English</b> · <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/src/branch/main/README.es.md">Español</a></sub>
</p>

---

**Search books like in a library, pick exactly the ones you want, and The Last Shelf downloads only
those files from the public book torrents.** Read them in the built-in reader and keep seeding
them so they never disappear. Every person who keeps and shares a book is one more copy that
survives: *the last shelf standing.*

<p align="center"><img src="assets/screenshots/library.jpg" alt="My books" width="880"></p>

## ✨ What it does

<table>
<tr>
<td width="50%" valign="top">

### 🎯 Only what you choose
Mark books with **Want**, take *everything by this author*, or write **rules** (language, format,
series, publisher, year, size…). Only those files are fetched, never the whole torrent.

</td>
<td width="50%" valign="top">

### 🧩 Books inside giant packages
Some books only live inside multi-terabyte `.tar` packages. The **piece engine** asks the swarm only
for the pieces holding your book, checks its md5 and seeds them. One book from a 3 TB package ≈ 256 MB.

</td>
</tr>
<tr>
<td valign="top">

### 📖 A library on your computer
Shelf or list view with covers, filters, and a reader for EPUB, PDF, CBZ, FB2, TXT, HTML and images.
It even recognises files without extensions.

</td>
<td valign="top">

### 🌱 Keep books alive
**Adopt** suggests books from nearly dead torrents; **Donate space** hands each person a different
~1 GB block of the rarest torrents (or whole torrents when they fit), so many small disks cover
everything. **What I keep** lists every piece you hold for the library, with a link that opens the
[torrent map](https://thelastshelf.org/map/) right on it (you show up as “anonymous” unless you choose otherwise).

</td>
</tr>
<tr>
<td valign="top">

### 💬 A community, no accounts
Comment on any book and flag bad files (won't open, wrong book, wrong details, malware…).
Pick a nickname and get a token: **no email, no password.** Forum at
[thelastshelf.org/community](https://thelastshelf.org/community/).

</td>
<td valign="top">

### 🔒 Yours, and private
Your lists and settings are kept on your computer: the catalog gets your rules and lists only to make a plan, and
does not save them. **Donate space**
tells the server which torrents Last Shelf handles, never the rest of your qBittorrent. No accounts, no tracking, no ads. Anonymous stats are off
until you turn them on in Settings; with them on, the torrents of the library that you already shared in qBittorrent by
yourself count too. They are recognised on your computer, and the rest is never sent. To show titles and covers, the app asks the catalog about your files by hash.
English, Español and Português; light and dark.

</td>
</tr>
</table>

## 🔄 How it works

```mermaid
flowchart LR
    A["🔎 Search<br>157M records"] --> B["✅ Choose<br>books or rules"]
    B --> C["🧮 Check sources<br>which torrents, which files"]
    C --> D["⬇ Built-in engine or qBittorrent<br>only those files"]
    C --> E["🧩 Piece engine<br>books inside packages"]
    D --> F["📖 Read<br>& keep seeding"]
    E --> F
```

The catalog lives on the project's servers (with mirrors), so nobody has to download it: the app
asks it what each book is and which torrent holds it, then downloads it with its built-in
engine, or with your own qBittorrent if you prefer.

## 🖼️ A look inside

<table>
  <tr>
    <td><img src="assets/screenshots/search.jpg" alt="Search"></td>
    <td><img src="assets/screenshots/book.jpg" alt="Book page"></td>
  </tr>
  <tr><td align="center"><b>Search</b></td><td align="center"><b>Book page</b></td></tr>
  <tr>
    <td><img src="assets/screenshots/library.jpg" alt="My books"></td>
    <td><img src="assets/screenshots/download.jpg" alt="Downloading and seeding"></td>
  </tr>
  <tr><td align="center"><b>My books</b></td><td align="center"><b>Downloading &amp; seeding</b></td></tr>
</table>

## 🚀 Getting started

Nothing else to install: the app downloads and shares by itself. Already use
**[qBittorrent](https://www.qbittorrent.org/) 4.5+**? Turn on its Web UI (Tools → Options → **Web UI**) and the app
will use it instead; you choose in **Settings**.

| | How | |
|---|---|---|
| 🪟 **Windows** | Download `LastShelf.exe` and double-click it. No Python needed. | [Download](https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest) |
| 🐍 **Without the .exe** (Windows, Linux, macOS) | Python 3.9 to 3.13, unzip, then `LastShelf.bat` (Windows) or `./lastshelf.sh`. The first run installs `libtorrent` by itself. | [.tar.gz / .zip](https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest) |
| 🐳 **Docker · NAS** | `docker compose up -d` brings up The Last Shelf **and** qBittorrent, password-protected. | [See below](#-docker) |

It opens in your browser at http://127.0.0.1:8765. Then:

1. **Search** and mark books with **Want**, or set **Rules**.
2. **Downloads** → *Check sources* → *Download N books*.
3. Read and manage everything in **My books**.

On Windows it has no window, only an icon next to the clock: a click opens the page, and right click → **Quit** closes
it. **Settings → Background** can open it when the computer starts (off by default).

**Updates.** When there is a new version you get a notice. `LastShelf.exe` can update itself: it downloads the new
one from Releases, compares its SHA-256 and reopens. Your books and settings stay. Turn the notice off in **Settings**.
Most updates only replace the app inside, not `LastShelf.exe`, so the one you download may be from an earlier release:
the first time you open it, it gets the newest app.

### 📖 calibre

In **Settings → Folder for calibre**, choose an empty folder. The app leaves there a copy of each finished book you asked
for, once. In calibre, choose the same folder in *Preferences → Adding books → Automatic adding*, accept its warning, and
close and open calibre. It deletes what it takes from that folder, but it only takes the copy, and you keep sharing the
original. Never point calibre at your download folder.

### 🐳 Docker

```sh
cp .env.example .env      # set your passwords
docker compose up -d      # The Last Shelf + qBittorrent, already wired together
```

Open `http://YOUR-SERVER:8765`; it asks for the user and password from `.env`. The image is built in
public: `docker pull git.thelastshelf.org/thelastshelf/lastshelf:latest`.

## 🔏 Built in public: check your download

Every file in [Releases](https://git.thelastshelf.org/thelastshelf/lastshelf/releases) is built by this repository's
[public workflow](.forgejo/workflows/build.yml) from the tagged source, never on someone's computer.
Each release lists the SHA-256 of its files and links to its build log. On Windows:

```bat
certutil -hashfile LastShelf.exe SHA256
```

The app needs no admin rights, installs no services, only talks to the catalog, this repository (to see if
there is a new version), the torrent network and your qBittorrent if you use it. To remove it, delete its folder and
`%LOCALAPPDATA%\TheLastShelf`, where the .exe unpacks its files.

**What is inside the .exe?** A [small launcher](windows/launcher.c) and an ordinary zip with Python, libtorrent and this
repository's files as they are. You can open it with 7-Zip and compare. The same source always gives the same .exe.

**Does your antivirus complain?** The .exe isn't signed, and some antivirus distrust any new unsigned program. Check its
SHA-256, or run it from source: it is the same program.

## 🗂️ The catalog

Served by the project from several mirrors. In **Settings → Catalog server** you can list several
addresses separated by spaces: if one doesn't answer, the next one is used.

**Known limits:** the catalog comes from the last public metadata dump (2026-02-08), so later files
appear without a record; positions for the 33 scihub packages from 2026 are still missing; the piece
engine seeds while The Last Shelf is open.

> **Independent project.** The Last Shelf is not part of Anna's Archive, Library Genesis, Z-Library,
> Sci-Hub or any other library, and does not speak for them. It hosts no books: it only uses the
> metadata and torrent lists those libraries made public. Everyone downloads and shares over
> BitTorrent at their own responsibility. When seeding, your IP is visible to the swarm, as with
> any torrent.

## 🤝 Contributing

Translations, testing, code and docs are all welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md), ask in
the [community](https://thelastshelf.org/community/) or open an issue.

## 💜 Support the project

Free forever: no paywalls, no accounts, no paid speed. The most valuable donation is **keeping the
app open and seeding**. To help pay for servers and disks, the donation addresses are on
[thelastshelf.org](https://thelastshelf.org/#support) and behind the 💜 link in the app.

## 📬 Contact

Questions, press or security reports: **thelastshelf@qrypty.com**

## 📜 License

[AGPL-3.0-or-later](LICENSE): use, study, change and share it, as long as you share your changes
under the same license.

## 📚 Thanks

To **Anna's Archive**, **Library Genesis**, **Z-Library**, **Sci-Hub** and everyone who seeds.
Their work and the data they made public make The Last Shelf possible. We don't speak for them.
