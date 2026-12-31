# The Last Shelf — self-hosted, VPN-isolated, CLI-driven, into Calibre/CWA

> **This is a fork for self-hosting.** The application itself — *The Last Shelf* — is an
> independent project by **thelastshelf.org**, licensed **AGPL-3.0-or-later**. All credit for
> the app goes to its authors. This fork **adds a deployment layer** (in [`deploy/`](deploy/))
> that runs it headless on a server, behind an existing **gluetun** VPN, driven entirely from
> the **command line**, dropping finished books into a **Calibre-Web-Automated (CWA)** ingest
> folder — plus a **7-day auto-prune**. Nothing in the application code is changed.
>
> Upstream: <https://git.thelastshelf.org/thelastshelf/lastshelf> · forked at `v1.5.1`
> (commit `b809781`). The original project README is preserved as
> [`README.upstream.md`](README.upstream.md).

---

## What The Last Shelf is

A BitTorrent client for books. A **catalog server** (metadata only) says which public torrent
holds a given book; a built-in **libtorrent "piece engine"** then downloads **only the pieces**
that make up your chosen book — even a single title out of a multi-terabyte package — verifies
its md5, and seeds it. No accounts, no trackers. See [`README.upstream.md`](README.upstream.md).

## What this fork adds

| Area | This fork |
|---|---|
| **VPN isolation** | Runs in an existing **gluetun** container's network namespace — *all* catalog + torrent traffic egresses through the VPN; if gluetun is down the app has **no network at all** (fail-closed, no IP leak). |
| **CLI** | [`deploy/lastshelf`](deploy/lastshelf) + [`deploy/cli.py`](deploy/cli.py): `search / get / pick / library / status / prune / …` driven over the local API via `docker exec` (no published ports needed). |
| **Auto-pick** | `lastshelf get "title"` searches and **chooses the best fetchable copy** automatically — skips container-only (`[pkg]`) entries, requires seeders, prefers `epub → azw3 → mobi → fb2 → pdf`. |
| **Calibre / CWA** | Finished books are copied once into a CWA ingest folder; CWA imports them into your library. |
| **Auto-prune** | A systemd timer stops seeding and deletes each download **7 days** after it was fetched (the library copy stays). |
| **Request hook** | A token-protected HTTP endpoint (`lastshelf-hook.service`, :8766) so Readarr/Overseerr/curl/scripts can trigger `lastshelf get`. |

## Architecture

```
  lastshelf (this container)  ──network_mode: container:gluetun──►  gluetun (your VPN)
   :8765 API  (basic auth, netns-only)                                 │ all catalog + torrent
   :6891 libtorrent piece engine                                       ▼ traffic over the VPN
        │ copies each finished *chosen* book once
        ▼
   CWA ingest folder  ──►  Calibre-Web-Automated imports it, then deletes it from ingest
        │
        ▼ 7 days after download
   systemd timer  ──►  stop seeding + delete the /downloads copy (library copy stays)
```

## Prerequisites

- A Docker host (built for **Saltbox**, but any host works) with:
  - a running **gluetun** container (named `gluetun`) — e.g. the Saltbox `sandbox` gluetun;
  - **Calibre-Web-Automated** (or Calibre auto-add) watching an **ingest folder**;
  - local disk for torrent data (not a cloud/union mount — it must support seeding).
- The app image: `git.thelastshelf.org/thelastshelf/lastshelf` (built in public by upstream).

## Deploy

```sh
# 1. Put the deployment somewhere on the host, e.g. /opt/lastshelf
mkdir -p /opt/lastshelf && cp -r deploy/* deploy/.env.example /opt/lastshelf/
cd /opt/lastshelf

# 2. Credentials (required — the UI/API is served on 0.0.0.0 inside the VPN netns)
cp .env.example .env
python3 -c 'import secrets;print("LASTSHELF_PASSWORD="+secrets.token_urlsafe(24))'   # paste into .env

# 3. Settings the app can't take from env: the Calibre ingest folder
mkdir -p data && cp config.example.json data/config.json   # edit "calibre_folder" if needed

# 4. Adjust docker-compose.yml: the gluetun container name, and the two host paths
#    (/downloads torrent data, and your CWA ingest folder). Pin the image by digest if you like.
docker compose up -d

# 5. Install the CLI wrapper + the auto-prune timer (paths assume /opt/lastshelf)
sudo install -m 0755 lastshelf /usr/local/bin/lastshelf
sudo install -m 0644 systemd/lastshelf-prune.service systemd/lastshelf-prune.timer /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now lastshelf-prune.timer
```

The container runs as uid **1000** — make sure `data/`, the torrent-data dir and the ingest
folder are writable by uid 1000.

> **Why no published port?** A container in gluetun's netns can't publish ports (that's
> gluetun's job). The CLI reaches the API via `docker exec`, so none is needed. To expose the
> web UI on `:8765`, add the port to the **gluetun** container itself.

## CLI usage

```sh
lastshelf get "Dune Frank Herbert"     # auto-pick the best fetchable copy + download
lastshelf get "Dune" --pdf             # prefer a format (--epub/--pdf/--fmt EXT)
lastshelf get <md5>                    # download one exact md5
lastshelf pick "Dune"                  # show what get would pick (no download)
lastshelf search "Dune" [--limit N]    # raw catalog results ([pkg] = container-only)
lastshelf mine                         # ONLY the books you chose + download/Calibre state
lastshelf library [--mine|--extras]    # all files (your books + incidental "extras")
lastshelf status                       # current task + your books (mine)
lastshelf wanted | want <md5> | unwant <md5> | download
lastshelf prune [--days N] [--dry-run] [<btih>]   # stop seeding + delete old downloads
lastshelf config | logs [-f|N] | restart | shell
lastshelf raw GET|POST /api/... [json]  # escape hatch to any endpoint
```

### The everyday workflow

```
lastshelf get "some book"
   → searches the catalog over the VPN
   → auto-picks the best fetchable copy (skips [pkg], needs seeders, prefers epub)
   → the piece engine downloads just that book's pieces over the VPN and md5-verifies it
   → the book is copied into the CWA ingest folder
   → CWA imports it into your Calibre library (new book = "1 added"; already-have = "duplicate")
   → 7 days later the download is auto-pruned (stops seeding, frees disk; library copy stays)
```

Then check what landed. `lastshelf mine` shows **only the books you chose**, with each one's
download state and whether it has been sent to Calibre — the incidental "extras" (neighbour
files that rode along in the same torrent pieces) are summarised, not listed:

```
$ lastshelf mine
  download   calibre  fmt    title
  ------------------------------------------------------------------------------
     ready      sent  epub   DUNE FRANK HERBERT
     ready      sent  epub   First Necromancer Book One
     ready      sent  epub   Rise of Zombert [eBook - NC Kids Digital Library
        42%  pending  epub   Some Book Still Downloading

Your books: 4 chosen — 3 downloaded, 3 sent to Calibre.
Plus 389 extra file(s) from shared torrent pieces — kept for seeding, NOT sent to Calibre.
```

- **download**: `ready` (complete + md5-verified) · `NN%` (still fetching) · `waiting`
- **calibre**: `sent` (copied to the ingest folder; CWA imports it) · `pending` (downloaded, awaiting the next 60 s copy cycle) · `-` (not downloaded yet)

`lastshelf status` is the same view prefixed with the current task. To see the full file list
(including every extra), use `library` with an optional filter:

```
$ lastshelf library --mine        # just the books you chose
$ lastshelf library --extras      # just the freebies that rode along
$ lastshelf library               # everything
450 file(s): 7 chosen, 443 extra; 450 downloaded.  [showing: all]
   state  fmt       size  title
   ready  epub   467.9KB  DUNE FRANK HERBERT
   ready  mobi   551.2KB  02 Dead and Berried  (extra)
   …
```

## Auto-prune (seed 7 days, then delete)

Age is measured from the newest file in each torrent's `/downloads` folder. After the cutoff
the engine stops seeding (and drops piece data) and the download folder is deleted. Books are
already in Calibre, so only the seeding copy is removed. "Donate space" torrents are never touched.

```sh
lastshelf prune --dry-run                 # preview what the 7-day rule would remove
systemctl list-timers lastshelf-prune.timer
sudo journalctl -u lastshelf-prune.service
```

Change the window by editing `--days 7` in `systemd/lastshelf-prune.service`, then
`sudo systemctl daemon-reload`.

## Request hook (other tools → `lastshelf get`)

A token-protected HTTP service lets other tools ask The Last Shelf to fetch a book — it extracts
a title/author or md5 and runs `lastshelf get` in the background.

```sh
# install (after the main deploy)
cp deploy/hook.py /opt/lastshelf/ && cp deploy/hook.env.example /opt/lastshelf/hook.env
python3 -c 'import secrets;print("HOOK_TOKEN="+secrets.token_urlsafe(24))'   # paste into hook.env; chmod 600
sudo install -m 0644 deploy/systemd/lastshelf-hook.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now lastshelf-hook.service
```

```
GET  /health                 -> 200 (no auth)
POST /get  (or GET /get)      -> 202, triggers a get   (token required)
```

Auth (any one): `X-Api-Key: <token>` · `Authorization: Bearer <token>` · `?token=<token>`.
Inputs (first match wins): `md5=<32hex>` · `query=<text>` · `title=<text>[&author=<text>]` ·
*arr webhook JSON (`book`/`books`/`remoteBook` + `author.authorName`, or `movie`/`series` title) ·
Overseerr/Jellyseerr `subject`. Optional `format=epub|pdf|azw3|mobi|fb2`. A `Test` event is a no-op 200.

```sh
curl -H "X-Api-Key: $TOKEN" -d '{"query":"The Hobbit Tolkien"}' http://HOST:8766/get
curl -G -H "X-Api-Key: $TOKEN" --data-urlencode "title=Dune" --data-urlencode "author=Herbert" \
     --data-urlencode "fmt=epub" http://HOST:8766/get
```

- **Readarr/Sonarr/Radarr** → Settings → Connect → **Webhook** (`http://HOST:8766/get?token=<token>`,
  POST), or the **Custom Script** [`deploy/readarr-custom-script.sh`](deploy/readarr-custom-script.sh).
- The hook binds `0.0.0.0` so containers reach it at the host; the **token** is the protection —
  firewall the port if the host is internet-facing.

## Configuration reference

**`.env`** — `LASTSHELF_USER`, `LASTSHELF_PASSWORD` (required); optional `LASTSHELF_SERVER`,
`LASTSHELF_SERVER_KEY`.

**compose `environment:`** — `LASTSHELF_HOST=0.0.0.0`, `LASTSHELF_FOLDER=/downloads`,
`LASTSHELF_PIECES_FOLDER=/downloads/pieces`, `LASTSHELF_PIECES_PORT=6891`,
`LASTSHELF_DOWNLOAD_METHOD=engine`.

**`data/config.json`** — settings not available as env vars, notably `calibre_folder` (the
ingest path inside the container). Keys are English (`download_method`, `calibre_folder`,
`readable_names`, `pieces`).

## Caveats

- **Seeding reach** depends on gluetun **port-forwarding**. With it off, downloads work
  (outbound to seeders) but there are no inbound connections, so your seeding reach is reduced.
  Enable it on gluetun and set `pieces_port` to the forwarded port to seed fully.
- **"Extras"**: a torrent piece (~MBs) can span several small files, so fetching one book
  sometimes completes neighbours for free. They appear in `library` tagged `(extra)` and are
  **not** copied to Calibre — only the books you chose are. Use `lastshelf mine` to see just
  your chosen books and whether each is downloaded / sent to Calibre.
- **Language**: the app's backend task log is hardcoded Spanish; the CLI translates those
  lines to English on the fly (`deploy/cli.py`, `_EN_RULES`).
- **Storage**: put `/downloads` on a large disk, not your system SSD — seeding data accumulates
  until the 7-day prune. The container path is always `/downloads`, so moving the host location
  later is just a one-line bind-mount change (the engine state, which only knows `/downloads/…`,
  is unaffected). Keep `data/` (small state) wherever is convenient.
- **Container-only (`[pkg]`) items**: some records (often scihub/zlib) live only inside huge
  packages whose internal position isn't in the catalog; these can't be isolated and are
  skipped by auto-pick. Prefer non-`[pkg]` copies.
- **Legal / privacy**: this seeds from public torrents; your IP is visible to the swarm — which
  is why it runs behind a VPN. Use at your own responsibility.

## Upstream & license

Licensed **AGPL-3.0-or-later** (see [`LICENSE`](LICENSE)) — the same license as upstream.
Because AGPL is copyleft, any changes you deploy publicly must be shared under the same license.

Sync with upstream:

```sh
git remote add upstream https://git.thelastshelf.org/thelastshelf/lastshelf
git fetch upstream && git merge upstream/main
```

## Credits

- **The Last Shelf** and all application code: the upstream project at
  <https://thelastshelf.org> / <https://git.thelastshelf.org/thelastshelf/lastshelf>, and
  everyone who seeds. This fork does not speak for them.
- Deployment layer (`deploy/`, this README): maintained in this fork.
