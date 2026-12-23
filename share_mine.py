"""Share the books you already have, from where they are, without touching them.

A torrent is shared in whole pieces, and a piece often holds the end of one book and the beginning of the next. With
only your file, those pieces at its edges are incomplete. When they are small we download them ("the edges"), so your
whole book can be shared; when they are big we don't, and only the pieces that fit inside your file are shared.

Your files are only ever read. It takes three rules, and none of them can be removed:
  - This has its own libtorrent session, apart from the engine that downloads (motor_piezas.py): that one renames,
    writes and deletes.
  - While something is being downloaded (FETCH), the torrent does not know where your files are: everything goes to
    our own folder. When your files are connected (SEED), the torrent is in upload mode with every priority at 0, so it
    never asks for anything. Without this, libtorrent "repairs" your file as soon as someone sends a different piece.
  - Stop sharing removes the torrent from the session without deleting files. Only our own folder is deleted.
If you change, move or delete a file, it is noticed and checked again before offering it.
"""
import hashlib
import json
import os
import shutil
import threading
import time

import libtorrent as lt

SEED, FETCH = "seed", "fetch"
SMALL_PIECE = 4 * 1024 ** 2    # edges of pieces up to this size are always worth it
MAX_RATIO = 1.5                # bigger ones, only if they are at most this many times the size of your book
MAX_TORRENTS = 500             # open at the same time: each one uses memory and announces itself
MAX_FETCHING = 15
FETCH_PATIENCE = 20 * 60       # seconds without receiving anything before going back to share what there is
FETCH_AGAIN = 12 * 3600        # and before trying that torrent again


def torrent_from(info, btih):
    """The saved "info" section of a .torrent -> torrent_info. Fails if it is not the one of that torrent."""
    if hashlib.sha1(info).hexdigest() != btih.lower():
        raise ValueError("this is not the data of that torrent")
    return lt.torrent_info(lt.bdecode(b"d4:info" + info + b"e"))


def signature(path):
    try:
        st = os.stat(path)
        return [st.st_size, st.st_mtime_ns]
    except OSError:
        return None


def edges(ti, indices):
    """(whole pieces with only those files, pieces to download so that those files can be shared entirely)."""
    fs, plen, size = ti.files(), ti.piece_length(), ti.total_size()
    mine = []
    for i in range(fs.num_files()):
        start, n = fs.file_offset(i), fs.file_size(i)
        if n and (i in indices or fs.file_flags(i) & lt.file_flags_t.flag_pad_file):
            if mine and mine[-1][1] == start:
                mine[-1][1] = start + n
            else:
                mine.append([start, start + n])
    whole = set()
    for a, b in mine:
        last = b // plen if b < size else ti.num_pieces()
        whole.update(range(-(-a // plen), last))
    want = set()
    for i in indices:
        start, n = fs.file_offset(i), fs.file_size(i)
        if n and (plen <= SMALL_PIECE or _cost(start, n, plen) <= n * MAX_RATIO):
            want.update((start // plen, (start + n - 1) // plen))
    return whole, want - whole


def _cost(start, n, plen):
    return plen * (1 if start // plen == (start + n - 1) // plen else 2)


def piece_bytes(ti, pieces):
    return sum(ti.piece_size(p) for p in pieces)


class ShareMine:
    def __init__(self, folder, port=6892, log=print, start=True, settings=None):
        self.dir, self.log = folder, log
        os.makedirs(folder, exist_ok=True)
        self.lock = threading.RLock()
        self.jobs, self.handles, self.sizes = {}, {}, {}
        self.later = {}       # btih -> when to open it again: libtorrent needs a moment to finish writing its .parts
        self.opened = {}      # btih -> your files as they were when it was opened, which is what the check read
        self.reviewed = set()  # btih whose edges were found in place after the last check
        self.dirty, self.alive, self.last_save, self.last_look = False, True, 0, time.time()
        try:
            with open(os.path.join(folder, "mine.json"), encoding="utf-8") as fh:
                self.jobs = json.load(fh)
        except (OSError, ValueError):
            pass
        self.ses = lt.session({
            "listen_interfaces": f"0.0.0.0:{port},[::]:{port}",
            "enable_dht": True, "enable_lsd": True, "enable_upnp": True, "enable_natpmp": True,
            "alert_mask": lt.alert.category_t.error_notification | lt.alert.category_t.status_notification
                          | lt.alert.category_t.storage_notification,
            "alert_queue_size": 20000, "user_agent": "Last Shelf/1.0 libtorrent/" + lt.__version__, **(settings or {})})
        for h in list(self.jobs):
            self._open(h)
        self.thread = threading.Thread(target=self._loop, daemon=True)
        if start:
            self.thread.start()

    # ------------------------------------------------------------------------------------------ disk
    def _path(self, h, end=""):
        return os.path.join(self.dir, h + end)

    def _write(self, path, data):
        with open(path + ".tmp", "wb") as fh:
            fh.write(data)
        os.replace(path + ".tmp", path)

    def _save(self):
        with self.lock:
            self.dirty, self.last_save = False, time.time()
            text = json.dumps(self.jobs, ensure_ascii=False)
        self._write(os.path.join(self.dir, "mine.json"), text.encode("utf-8"))

    def _forget_check(self, h):
        if h in self.jobs:
            self.jobs[h]["checked"] = None
        try:
            os.remove(self._path(h, ".resume"))
        except OSError:
            pass

    # ------------------------------------------------------------------------------------------ torrents
    def _params(self, h):
        """The torrent in the state its job says. The only place where your files and libtorrent meet."""
        job = self.jobs[h]
        with open(self._path(h, ".info"), "rb") as fh:
            ti = torrent_from(fh.read(), h)
        p = lt.parse_magnet_uri(job["magnet"]) if job.get("magnet") else lt.add_torrent_params()
        p.ti = ti
        p.save_path = os.path.join(self.dir, h)  # our own folder, in both states
        p.file_priorities = [0] * ti.num_files()  # nothing becomes a file: the edges go to libtorrent's .parts
        p.flags &= ~(lt.torrent_flags.auto_managed | lt.torrent_flags.paused)
        if job["state"] == FETCH:
            want = set(job["edges"])
            p.piece_priorities = [4 if i in want else 0 for i in range(ti.num_pieces())]
            p.flags &= ~lt.torrent_flags.upload_mode
            return p, ti
        p.piece_priorities = [0] * ti.num_pieces()
        p.flags |= lt.torrent_flags.upload_mode
        fs = ti.files()
        p.renamed_files = {int(i): f["path"] for i, f in job["files"].items()
                           if f["signature"] and f["signature"][0] == fs.file_size(int(i))}
        try:  # already checked in a previous session, and nothing changed since: no need to read it all again
            with open(self._path(h, ".resume"), "rb") as fh:
                old = lt.read_resume_data(fh.read())
            if job.get("checked") and job["checked"] == {i: signature(f["path"]) for i, f in job["files"].items()}:
                p.have_pieces, p.verified_pieces = old.have_pieces, old.verified_pieces
        except (OSError, RuntimeError, ValueError):
            pass
        return p, ti

    def _close(self, h, wait=2.0):
        """Takes it out of the session, to be opened again in its new state."""
        old = self.handles.pop(h, None)
        if old is not None:
            if old.is_valid():
                old.flush_cache()
            self.ses.remove_torrent(old)
        self.reviewed.discard(h)
        self.later[h] = time.time() + (wait if old is not None else 0)

    def _open(self, h):
        self.later.pop(h, None)
        try:
            p, ti = self._params(h)
            os.makedirs(p.save_path, exist_ok=True)
            self.sizes[h] = (ti.piece_length(), ti.total_size(), ti.num_pieces())
            self.opened[h] = {i: f["signature"] for i, f in self.jobs[h]["files"].items()}
            self.handles[h] = self.ses.add_torrent(p)
        except (OSError, RuntimeError, ValueError) as e:
            self.log(f"Share mine: {h[:8]}: {e}")

    def add(self, btih, info, magnet, files, name="", fetch=True):
        """files: {index in the torrent: path of your file}. Only those with the right size are taken; libtorrent
        checks their content. Returns how many were taken."""
        h = btih.lower()
        ti = torrent_from(info, h)
        fs, good = ti.files(), {}
        for i, path in files.items():
            sig = signature(path)
            if 0 <= int(i) < fs.num_files() and sig and sig[0] == fs.file_size(int(i)):
                good[str(int(i))] = {"path": os.path.abspath(path), "signature": sig}
        with self.lock:
            before = (self.jobs.get(h) or {}).get("files") or {}
            if not good or all(before.get(i) == f for i, f in good.items()):
                return len(good)
            allf = {**before, **good}
            whole, want = edges(ti, {int(i) for i in allf})
            if not fetch:
                want = set()
            if not whole and not want:
                return 0  # nothing of this could ever be shared
            self._write(self._path(h, ".info"), info)
            self._forget_check(h)
            done = set((self.jobs.get(h) or {}).get("done") or ())
            self.jobs[h] = {"name": name, "magnet": magnet, "files": allf, "edges": sorted(want - done),
                            "done": sorted(done), "state": SEED, "next": 0, "got": 0, "tries": 0}
            self._close(h)
            self.dirty = True
        return len(good)

    def remove(self, btih):
        """Stops sharing. Your files stay as they are; only what we downloaded is deleted."""
        h = btih.lower()
        with self.lock:
            self._close(h)
            self.later.pop(h, None)
            if self.jobs.pop(h, None) is None:
                return
            self._save()
        for _ in range(20):  # libtorrent closes its files a moment later
            shutil.rmtree(self._path(h), ignore_errors=True)
            if not os.path.exists(self._path(h)):
                break
            time.sleep(0.25)
        for end in (".info", ".resume"):
            try:
                os.remove(self._path(h, end))
            except OSError:
                pass

    def remove_all(self):
        for h in list(self.jobs):
            self.remove(h)

    # ------------------------------------------------------------------------------------------ its own work
    def _loop(self):
        while self.alive:
            self.ses.wait_for_alert(2000)
            try:
                self.step()
            except Exception as e:  # noqa: BLE001 - one bad torrent does not stop the others
                self.log(f"Share mine: {e}")
            time.sleep(1)

    def step(self):
        for a in self.ses.pop_alerts():
            if isinstance(a, lt.save_resume_data_alert):
                h = str(a.handle.info_hashes().v1).lower()
                with self.lock:  # one that was asked before the last change is worth nothing: it is another handle
                    if h in self.jobs and self.jobs[h]["state"] == SEED and self.handles.get(h) == a.handle:
                        self._write(self._path(h, ".resume"), lt.write_resume_data_buf(a.params))
                        self.jobs[h]["checked"] = self.opened[h]
                        self.dirty = True
            elif isinstance(a, lt.torrent_checked_alert):
                h = str(a.handle.info_hashes().v1).lower()
                if h in self.jobs and self.jobs[h]["state"] == SEED and a.handle.is_valid():
                    a.handle.save_resume_data(lt.torrent_handle.save_info_dict)
        now = time.time()
        if now - self.last_look > 60:
            self.last_look = now
            self.look_for_changes()
        with self.lock:
            for h in [h for h, t in self.later.items() if t <= now]:
                self._open(h)
            for h, job in self.jobs.items():
                if job["state"] == SEED and h not in self.reviewed and self._checked(h):
                    self._review(h, job)
            fetching = 0
            for h, job in list(self.jobs.items()):
                if job["state"] != FETCH:
                    continue
                fetching += 1
                if not self._checked(h):
                    continue
                st = self.handles[h].status()
                have = st.pieces
                if all(have[p] for p in job["edges"]):
                    job.update(done=sorted(set(job["done"]) | set(job["edges"])), edges=[], tries=0)
                    self._to_seed(h)
                    continue
                if st.total_payload_download > job["got"]:
                    job["got"], job["since"] = st.total_payload_download, now
                if now - job.get("since", now) > FETCH_PATIENCE:
                    job["next"] = now + FETCH_AGAIN
                    done = {p for p in job["edges"] if have[p]}
                    job.update(done=sorted(set(job["done"]) | done), edges=[p for p in job["edges"] if p not in done], tries=0)
                    self._to_seed(h)
            for h, job in self.jobs.items():
                if fetching >= MAX_FETCHING:
                    break
                if job["state"] == SEED and job["edges"] and now >= job["next"] and self._checked(h):
                    job.update(state=FETCH, got=0, since=now)
                    self._forget_check(h)
                    self._close(h)
                    self.dirty, fetching = True, fetching + 1
        if self.dirty and now - self.last_save > 10:
            self._save()

    def _checked(self, h):
        hd = self.handles.get(h)
        return hd is not None and hd.is_valid() and hd.status().state not in (
            lt.torrent_status.checking_files, lt.torrent_status.checking_resume_data)

    def _to_seed(self, h):
        self.jobs[h]["state"] = SEED
        self._forget_check(h)
        self._close(h)
        self.dirty = True

    def _review(self, h, job):
        """After a check: are the edges we downloaded there? If not, check again, and then download them again."""
        self.reviewed.add(h)
        have = self.handles[h].status().pieces
        lost = [p for p in job["done"] if not have[p]]
        if not lost or job["tries"] > 2 or any(not f["signature"] for f in job["files"].values()):
            return
        job["tries"] += 1
        self.dirty = True
        if job["tries"] <= 1:
            self.reviewed.discard(h)
            self._forget_check(h)
            self.handles[h].force_recheck()
        else:
            job.update(done=[p for p in job["done"] if have[p]], edges=sorted(set(job["edges"]) | set(lost)))

    def look_for_changes(self):
        """You edited, moved or deleted a file: check it again before going on offering it."""
        n = 0
        with self.lock:
            for h, job in self.jobs.items():
                changed = False
                for f in job["files"].values():
                    sig = signature(f["path"])
                    if sig != f["signature"]:
                        f["signature"], changed = sig, True
                if changed:
                    n += 1
                    self.dirty = True
                    job["tries"] = 0
                    if job["state"] == SEED:
                        self._forget_check(h)
                        self._close(h)
        return n

    def close(self):
        self.alive = False
        if self.thread.is_alive():
            self.thread.join(5)
        self._save()
        self.ses.pause()

    # ------------------------------------------------------------------------------------------ for the page
    def paths(self):
        with self.lock:
            return [f["path"] for job in self.jobs.values() for f in job["files"].values()]

    def status(self):
        out = []
        with self.lock:
            for h, job in self.jobs.items():
                hd = self.handles.get(h)
                st = hd.status() if hd is not None and hd.is_valid() else None
                plen, total, pieces = self.sizes.get(h, (0, 0, 0))
                checking = bool(st) and not self._checked(h)
                out.append({"btih": h, "name": job["name"], "books": len(job["files"]), "state": job["state"],
                            "checking": checking, "missing": sum(not f["signature"] for f in job["files"].values()),
                            "edges_left": len(job["edges"]) * plen,
                            "shared": min(st.num_pieces * plen, total) if st and job["state"] == SEED and not checking else 0,
                            "up": st.upload_rate if st else 0, "down": st.download_rate if st else 0,
                            "uploaded": st.all_time_upload if st else 0, "peers": st.num_peers if st else 0})
        return out
