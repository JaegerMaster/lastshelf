#!/usr/bin/env python3
"""The Last Shelf CLI client. Runs INSIDE the lastshelf container (shares gluetun's
netns) and talks to the local API on 127.0.0.1:8765 with HTTP basic auth taken from
the container's own LASTSHELF_USER / LASTSHELF_PASSWORD environment.

Invoked from the host via /usr/local/bin/lastshelf, which pipes this file into
`docker exec -i lastshelf python -I - <args>`.
"""
import sys, os, json, base64, time, re, shutil
import urllib.request as ureq
import urllib.parse as uparse

BASE = "http://127.0.0.1:8765"
_CRED = base64.b64encode((os.environ.get("LASTSHELF_USER", "") + ":" +
                          os.environ.get("LASTSHELF_PASSWORD", "")).encode()).decode()


def api(path, method="GET", body=None, timeout=60):
    data = None
    headers = {"Authorization": "Basic " + _CRED}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    r = ureq.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        resp = ureq.urlopen(r, timeout=timeout)
        raw = resp.read()
    except ureq.HTTPError as e:
        sys.exit(f"API {e.code} on {method} {path}: {e.read()[:300].decode('utf-8', 'replace')}")
    except Exception as e:
        sys.exit(f"cannot reach LastShelf API ({e}). Is the container up? `lastshelf logs`")
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except ValueError:
        return raw.decode("utf-8", "replace")


def _trunc(s, n):
    s = str(s or "")
    return s if len(s) <= n else s[: n - 1] + "\u2026"


def _hsize(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return ""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024


_HEX32 = re.compile(r"^[0-9a-f]{32}$")
# reading-friendly first; lower = better. pdf is often a scan, so below the reflowable formats.
_FMT_RANK = {"epub": 0, "azw3": 1, "azw": 1, "mobi": 2, "fb2": 3, "pdf": 4, "djvu": 5,
             "cbz": 6, "cbr": 6, "txt": 7, "html": 7}


def _seeders(b):
    s = b.get("seeders")
    if isinstance(s, bool):
        return 0
    if isinstance(s, (int, float)):
        return int(s)
    if isinstance(s, str) and s.isdigit():
        return int(s)
    return 0


def _fetchable(b):
    """A copy the piece engine can actually isolate: in a torrent, not container-only."""
    return bool(b.get("en_torrent")) and not b.get("solo_contenedor")


def _best(query, force_fmt=None, window=15):
    """Search and auto-pick the best fetchable copy. Returns (item, candidates, total)."""
    d = api("/api/search?" + uparse.urlencode({"q": query}))
    results = d.get("resultados", []) if isinstance(d, dict) else []
    total = d.get("total") if isinstance(d, dict) else len(results)
    cands = [b for b in results[:window] if _fetchable(b)]
    if not cands:
        return None, [], total

    def rank(b):
        ext = (b.get("extension") or "").lower()
        if force_fmt:
            fr = -1 if ext == force_fmt.lower() else _FMT_RANK.get(ext, 8)
        else:
            fr = _FMT_RANK.get(ext, 8)
        sd = _seeders(b)
        size = b.get("tamano") or 0
        try:
            size = int(size)
        except (TypeError, ValueError):
            size = 0
        # 1) items with known seeders first, 2) best format, 3) most seeders, 4) smallest
        return (0 if sd > 0 else 1, fr, -sd, size)

    cands.sort(key=rank)
    return cands[0], cands, total


def _describe(b):
    return (f"{b.get('md5')}  {_trunc(b.get('titulo'), 45)}  "
            f"{_trunc(b.get('autor'), 20)}  {b.get('extension')}  "
            f"{_hsize(b.get('tamano'))}  {_seeders(b)} seeders")


def cmd_search(args):
    if not args:
        sys.exit("usage: lastshelf search <query...> [--limit N]")
    limit = 25
    if "--limit" in args:
        i = args.index("--limit")
        limit = int(args[i + 1]); del args[i:i + 2]
    q = " ".join(args)
    d = api("/api/search?" + uparse.urlencode({"q": q}))
    items = d.get("resultados", []) if isinstance(d, dict) else []
    total = d.get("total")
    if not items:
        print(f"No results for: {q}")
        return
    print(f"{'#':>2}  {'md5':32}  {'title':45}  {'author':22}  {'yr':4}  {'fmt':5}  {'size':>7}  seed")
    print("-" * 134)
    for i, b in enumerate(items[:limit], 1):
        flag = " [pkg]" if b.get("solo_contenedor") else ""
        print(f"{i:>2}  {b.get('md5',''):32}  {_trunc(b.get('titulo'),45):45}  "
              f"{_trunc(b.get('autor'),22):22}  {str(b.get('anio') or ''):4}  "
              f"{_trunc(b.get('extension'),5):5}  {_hsize(b.get('tamano')):>7}  {b.get('seeders') or '?'}{flag}")
    shown = min(limit, len(items))
    print(f"\nshowing {shown} of {total} match(es). [pkg] = lives only inside a big package (piece engine).")
    print("next: lastshelf get <md5> [md5 ...]")


def _want(md5, desc=""):
    md5 = md5.lower()
    if len(md5) != 32 or any(c not in "0123456789abcdef" for c in md5):
        sys.exit(f"not a 32-hex md5: {md5}")
    api("/api/listas", "POST", {"md5": md5, "lista": "quiero", "desc": desc})
    return md5


def cmd_want(args):
    if not args:
        sys.exit("usage: lastshelf want <md5> [description]")
    md5 = _want(args[0], " ".join(args[1:]))
    print(f"added to Want: {md5}")


def cmd_unwant(args):
    if not args:
        sys.exit("usage: lastshelf unwant <md5>")
    api("/api/listas", "POST", {"md5": args[0].lower(), "accion": "quitar"})
    print(f"removed from Want: {args[0].lower()}")


def cmd_wanted(_):
    d = api("/api/listas")
    want = d.get("quiero") or {}
    if not want:
        print("Want list is empty.")
        return
    for md5, desc in want.items():
        print(f"  {md5}  {desc or ''}")
    print(f"\n{len(want)} book(s) in Want. Run: lastshelf download")


def _poll_task(label="task", quiet=False):
    """Wait while the planning/queue task runs, streaming new log lines."""
    seen = 0
    start = time.time()
    while True:
        t = api("/api/tarea")
        log = t.get("log") or []
        for line in log[seen:]:
            if not quiet:
                print("  " + (line if isinstance(line, str) else json.dumps(line)))
        seen = len(log)
        if not t.get("activa"):
            if t.get("fin"):
                print(f"{label} finished: {t.get('fin')}")
            return t
        if time.time() - start > 600:
            print(f"{label} still running after 10m; detaching. Check: lastshelf status")
            return t
        time.sleep(3)


def _download(check=True):
    api("/api/descargar", "POST", {"check": check, "max_torrents": 0, "contenedores": True})


def _split_fmt(args):
    """Pull a --fmt EXT / --pdf / --epub preference out of args; return (args, force_fmt)."""
    force = None
    out = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--fmt" and i + 1 < len(args):
            force = args[i + 1].lower(); i += 2; continue
        if a.startswith("--") and a[2:].lower() in ("epub", "pdf", "azw3", "mobi", "fb2", "cbz"):
            force = a[2:].lower(); i += 1; continue
        out.append(a); i += 1
    return out, force


def _autopick(args):
    """Resolve args to a single md5: a 32-hex md5 is used as-is; free text is searched
    and the best fetchable copy is chosen automatically. Exits with guidance if none."""
    args, force = _split_fmt(args)
    if len(args) == 1 and _HEX32.match(args[0].lower()):
        return args[0].lower(), None
    query = " ".join(args)
    best, cands, total = _best(query, force_fmt=force)
    if not best:
        print(f"No fetchable copy for: {query}")
        print(f"(every match is container-only [pkg] or not in a torrent; {total} total match(es).)")
        print("See them all with:  lastshelf search \"" + query + "\"")
        sys.exit(2)
    return best["md5"].lower(), (best, cands)


def cmd_pick(args):
    if not args:
        sys.exit('usage: lastshelf pick "<query>" [--epub|--pdf|--fmt EXT]')
    md5, info = _autopick(args)
    if info is None:
        print(f"(md5 given directly) {md5}")
        return
    best, cands = info
    print("auto-pick: " + _describe(best))
    others = [c for c in cands if c.get("md5") != best.get("md5")][:4]
    if others:
        print("alternatives:")
        for c in others:
            print("  " + _describe(c))
    print("\ndownload it with:  lastshelf get " + md5)


def cmd_get(args):
    if not args:
        sys.exit('usage: lastshelf get <md5 | "search text"> [--epub|--pdf|--fmt EXT]')
    # all bare md5s -> take them verbatim; otherwise treat the args as a query and auto-pick one
    plain, _ = _split_fmt(args)
    if plain and all(_HEX32.match(a.lower()) for a in plain):
        picked = [a.lower() for a in plain]
    else:
        md5, info = _autopick(args)
        if info is not None:
            print("auto-picked: " + _describe(info[0]))
        picked = [md5]
    for m in picked:
        _want(m)
    print(f"added {len(picked)} book(s) to Want; checking sources and starting download\u2026")
    _download(check=True)
    _poll_task("plan")
    print("\nqueued to the piece engine. Download/seed progress:")
    cmd_library([])
    print("\n(finished books are copied into the CWA ingest folder automatically.)")


def cmd_download(_):
    _download(check=True)
    print("checking sources and downloading the Want list\u2026")
    _poll_task("plan")
    cmd_library([])


def cmd_library(_):
    d = api("/api/mis_libros")
    books = d.get("libros") if isinstance(d, dict) else None
    if books is None and isinstance(d, dict):
        books = d.get("resultados") or []
    books = books or []
    if not books:
        print("Library is empty (nothing downloaded yet).")
        return
    done = sum(1 for b in books if b.get("existe"))
    print(f"{len(books)} file(s) in library, {done} ready:")
    print(f"  {'state':>6}  {'fmt':5}  {'size':>7}  title")
    for b in books[:60]:
        lib = b.get("libro") or {}
        prog = b.get("progreso")
        if b.get("existe"):
            ps = "ready"                       # file complete and md5-verified
        elif isinstance(prog, (int, float)):
            ps = f"{prog:.0f}%"                # torrent-level progress while still fetching
        else:
            ps = "-"
        tag = "  (extra)" if b.get("motivo") == "extra" else ""
        print(f"  {ps:>6}  {_trunc(b.get('formato'),5):5}  {_hsize(b.get('tamano')):>7}  "
              f"{_trunc(lib.get('titulo') or b.get('archivo'),58)}{tag}")
    if len(books) > 60:
        print(f"  \u2026 and {len(books) - 60} more")


def cmd_status(_):
    t = api("/api/tarea")
    cal = api("/api/calibre")
    active = "running: " + (t.get("nombre") or "?") if t.get("activa") else "idle"
    print(f"task:    {active}")
    if t.get("log"):
        print("  last:  " + str(t["log"][-1]))
    folder = cal.get("folder") or "(not set)"
    prob = cal.get("problem")
    print(f"calibre: folder={folder} copied={cal.get('books', 0)}" + (f" PROBLEM={prob}" if prob else ""))
    cmd_library([])


def cmd_config(_):
    c = api("/api/config")
    for k in ("metodo_descarga", "calibre_folder", "carpeta", "carpeta_piezas", "puerto_piezas", "servidor", "piezas"):
        print(f"  {k:16} = {c.get(k)!r}")


def _newest_mtime(path):
    newest = 0.0
    if os.path.isfile(path):
        return os.path.getmtime(path)
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                newest = max(newest, os.path.getmtime(os.path.join(root, f)))
            except OSError:
                pass
    if not newest:
        try:
            newest = os.path.getmtime(path)
        except OSError:
            newest = 0.0
    return newest


def _dir_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def cmd_prune(args):
    """Stop seeding and delete the download files of torrents older than N days (default 7).
    The books have already been copied into Calibre, so only the seeding copy is removed."""
    days = 7
    dry = False
    only = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--days" and i + 1 < len(args):
            days = float(args[i + 1]); i += 2; continue
        if a in ("--dry-run", "-n"):
            dry = True; i += 1; continue
        if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", a.lower()):   # btih (SHA-1 / v2)
            only = a.lower(); i += 1; continue
        sys.exit(f"prune: unexpected arg {a!r} (usage: prune [--days N] [--dry-run] [<btih>])")

    now = time.time()
    cutoff = days * 86400
    torrents = (api("/api/piezas") or {}).get("torrents", [])
    rows = (api("/api/mis_libros") or {})
    rows = rows.get("libros") or rows.get("resultados") or []
    folder_of = {}
    for b in rows:
        h = (b.get("hash") or "").lower()
        r = b.get("ruta") or ""
        if h and r and h not in folder_of:
            folder_of[h] = os.path.dirname(r)

    removed = freed = 0
    examined = 0
    for t in torrents:
        h = (t.get("btih") or "").lower()
        if only and h != only:
            continue
        if t.get("donado"):            # space lent via "Donate space" — never ours to delete
            continue
        folder = folder_of.get(h)
        if not folder or not os.path.isdir(folder):
            continue
        examined += 1
        age = now - _newest_mtime(folder)
        if age < cutoff and not only:
            continue
        size = _dir_size(folder)
        age_d = age / 86400
        if dry:
            print(f"would prune {h}  age {age_d:.1f}d  {_hsize(size):>8}  {folder}")
            removed += 1; freed += size
            continue
        resp = api("/api/piezas/quitar", "POST", {"btih": h})   # stop seeding + drop piece data
        target = resp.get("carpeta") if isinstance(resp, dict) else None
        if not target or not os.path.isdir(target):
            target = folder
        shutil.rmtree(target, ignore_errors=True)
        print(f"pruned {h}  age {age_d:.1f}d  freed {_hsize(size)}  {target}")
        removed += 1; freed += size

    tag = "(dry-run) " if dry else ""
    if not removed:
        print(f"nothing to prune (examined {examined} torrent(s); none older than {days:g}d).")
    else:
        print(f"\n{tag}{'would stop' if dry else 'stopped'} seeding and "
              f"{'would free' if dry else 'freed'} ~{_hsize(freed)} across {removed} torrent(s).")


def cmd_raw(args):
    if len(args) < 2:
        sys.exit("usage: lastshelf raw <GET|POST> <path> [json-body]")
    method, path = args[0].upper(), args[1]
    body = json.loads(args[2]) if len(args) > 2 else None
    print(json.dumps(api(path, method, body), indent=2, ensure_ascii=False))


COMMANDS = {
    "search": cmd_search, "want": cmd_want, "unwant": cmd_unwant, "wanted": cmd_wanted,
    "get": cmd_get, "pick": cmd_pick, "download": cmd_download, "library": cmd_library,
    "status": cmd_status, "config": cmd_config, "prune": cmd_prune, "raw": cmd_raw,
}


def main():
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print("The Last Shelf CLI (behind gluetun VPN). Commands:")
        print("  search <query...> [--limit N]   search the catalog")
        print('  get <md5 | "search text">       auto-pick best fetchable copy + download')
        print('                                  (opt: --epub/--pdf/--fmt EXT to prefer a format)')
        print('  pick "<search text>"            show what get would auto-pick (no download)')
        print("  want <md5> [desc] / unwant <md5> / wanted")
        print("  download                        download everything in the Want list")
        print("  library                         downloaded / in-progress books")
        print("  status                          current task + calibre ingest + library")
        print("  prune [--days N] [--dry-run]     stop seeding + delete files older than N days (def 7)")
        print("  config                          effective settings")
        print("  logs                            container logs (handled by the wrapper)")
        print("  raw <GET|POST> <path> [json]    call any /api/* endpoint")
        return
    cmd = COMMANDS.get(argv[0])
    if not cmd:
        sys.exit(f"unknown command: {argv[0]} (try: lastshelf help)")
    cmd(argv[1:])


if __name__ == "__main__":
    main()
