# SPDX-License-Identifier: AGPL-3.0-or-later
"""Calculates the download plans and goes on with them."""

import contextlib
import os
import re
import threading
import time

import lastshelf_nucleo as core


# which collection a torrent comes from, by a bit of its path (the first that matches wins)
COLLECTIONS = [("zlib3", "Z-Library 3"), ("pilimi-zlib", "Z-Library"), ("/zlib/", "Z-Library"),
               ("libgen_rs_non_fic", "Libgen.rs non-fiction"), ("libgen_rs_fic", "Libgen.rs fiction"),
               ("libgen_li_fiction_rus", "Libgen.li Russian fiction"), ("libgen_li_fic", "Libgen.li fiction"),
               ("libgen_li_non_fic", "Libgen.li non-fiction"), ("libgen_li_comics", "Libgen.li comics"),
               ("libgen_li_magazines", "Libgen.li magazines"), ("duxiu", "DuXiu"), ("scihub", "Sci-Hub"),
               ("upload_files", "Community uploads"), ("nexusstc", "Nexus/STC"), ("magzdb", "MagzDB"),
               ("hathitrust", "HathiTrust"), ("/ia/", "Internet Archive"), ("ia2_", "Internet Archive"),
               ("libgen_li_standarts", "Libgen.li standards"), ("world_lending_library", "World Lending Library")]


def collection_of(torrent_path):
    """A readable name for the collection: "external/libgen_rs_fic/f_1.torrent" -> "Libgen.rs fiction"."""
    for bit, name in COLLECTIONS:
        if bit in torrent_path:
            return name
    parts = torrent_path.split("/")
    folder = parts[-2] if len(parts) > 1 else ""
    if folder.endswith("__aacid") and parts[-1].count("__") >= 2:  # "...__aacid__upload_files_x__date"
        folder = parts[-1].split("__")[2]
    return folder.replace("_", " ").replace("-", " ").strip().title()


def plan_books(plan, wanted):
    """{md5: {estado, btih, ruta, coleccion, bytes}} with what the plan already has. estado: "listo" (a loose file of
    the torrent), "paquete" (inside a .tar/.zip) or "sin_torrent". bytes is null if unknown. What cannot be matched to
    an md5 (aacid keys, zlib ids) is left out: the page shows it as not checked."""
    is_md5 = re.compile(r"[0-9a-f]{32}").fullmatch
    wanted = {k.lower() for k in wanted or {}}
    books = {}
    for x in plan.get("torrents") or []:
        base = {"btih": (x.get("btih") or "").lower(), "ruta": x.get("ruta") or "", "coleccion": collection_of(x.get("ruta") or "")}
        packed = bool(x.get("piezas") or x.get("contenedor"))
        only = x.get("bytes") if x.get("archivos") == 1 else None  # only one file chosen: that is its size
        for lb in x.get("libros") or []:  # books inside packages (piece engine)
            md5 = str(lb.get("md5") or "").lower()
            if is_md5(md5):
                books.setdefault(md5, dict(base, estado="paquete", bytes=lb.get("tam") or only))
        for k in x.get("claves") or []:
            md5 = str(k).lower()
            if is_md5(md5):
                books.setdefault(md5, dict(base, estado="paquete" if packed else "listo", bytes=only))
    # sin_torrent: the plan only says how many. The md5s asked for in this plan that do not show up are the missing ones
    # plus those that came with another key (zlib ids, aacid). If there are as many as sin_torrent, there are none of the
    # second kind: the ones from "Want" among them are exactly the missing ones. Asking for no doubtful ones at all left a
    # missing book in "Not started" forever as soon as a single zlib file came with its id.
    res = plan.get("resumen") or {}
    without = res.get("sin_torrent") or {}
    asked = {str(m).lower() for r in (plan.get("reglas") or {}).get("siempre") or [] for m in r.get("md5") or []}
    missing = sorted((wanted & asked) - set(books))
    if without.get("archivos") and missing and len(asked - set(books)) == without["archivos"]:
        for md5 in missing:
            books[md5] = {"estado": "sin_torrent", "bytes": without.get("bytes") if len(missing) == 1 else None}
    return books


def says_something(rule):
    """False for a rule without any condition: it would be true for every book of the catalog."""
    return bool(rule) and (not isinstance(rule, dict) or any(v not in (None, "", []) for k, v in rule.items() if not k.startswith("_")))


class Stopped(Exception):
    """You pressed Stop: the task ends there, and it is not an error."""


class Plans:
    ASK_FIRST = 20 * 1024 ** 3  # a download whose size you have not seen yet starts by itself only below this

    def __init__(self, read_json, save_json, path, config, server, free_space, unfinished, download):
        self._read_json = read_json
        self._save_json = save_json
        self._path = path
        self._config = config
        self._server = server
        self._free_space = free_space
        self._unfinished = unfinished
        self._download = download
        self._auto_lock = threading.RLock()
        self._books = {"key": None, "books": {}}  # the plan does not change between requests: do not work it out every time

    def final_rules(self):
        """Your rules + your lists: 'quiero' (want) goes to 'siempre' (always), 'no_quiero' to 'excluir' (exclude)."""
        r = self._read_json("reglas.json", {"incluir": [], "excluir": [], "siempre": []})
        lists = self._read_json("listas.json", {"quiero": {}, "no_quiero": {}})
        r = {k: [x for x in (r.get(k) or []) if says_something(x)] for k in ("incluir", "excluir", "siempre")}
        if lists.get("quiero"):
            r["siempre"].append({"md5": sorted(lists["quiero"])})
        if lists.get("no_quiero"):
            r["excluir"].append({"md5": sorted(lists["no_quiero"])})
        return r

    def sent(self):
        """Torrents of this same plan already sent to download, from the parts before. A plan too big for one answer
        comes in parts, and this is how we ask for the next one."""
        x = self._read_json("plan_sent.json", {})
        return x.get("torrents", []) if x.get("rules") == self.final_rules() else []

    def _mark_sent(self, hashes):
        self._save_json("plan_sent.json", {"rules": self.final_rules(), "torrents": sorted(set(self.sent()) | set(hashes))})

    # --- plans too big for one go -------------------------------------------------
    # The server cuts them in parts (the torrents closest to disappearing first) and we follow them by ourselves: when a
    # part is nearly done we ask for the next one, until the plan ends or the disk is almost full. plan_auto.json keeps
    # where we are, so it goes on after closing the app.
    def auto(self, **changes):
        with self._auto_lock:
            a = self._read_json("plan_auto.json", {})
            if changes:
                a.update(changes)
                self._save_json("plan_auto.json", a)
            return a

    def _that_fit(self, torrents):
        """The first ones that fit in the disk."""
        room = self._free_space()
        if room is None:
            return [x["btih"].lower() for x in torrents]
        out = []
        for x in torrents:
            need = max(x.get("bytes_piezas") or 0, x.get("bytes") or 0)
            if need <= room:
                room -= need
                out.append(x["btih"].lower())
        return out

    def go_on(self, t):
        """Sends what is left of the current part, or asks for the next one. Used by the button and by the loop."""
        plan = self._read_json("plan.json", None)
        left = lambda p: [x for x in p["torrents"] if x.get("btih") and x["btih"].lower() not in set(self.sent())]
        if not plan or plan.get("reglas") != self.final_rules():
            self.auto(on=False, state="changed")
            raise RuntimeError("Tus reglas o listas cambiaron desde que calculaste el plan: vuelve a calcularlo.")
        rest = left(plan)
        if not rest and (plan.get("resumen") or {}).get("part"):
            try:
                self.calculate(t, bool(self.auto().get("packages")), True)
            except Stopped:
                self.auto(on=False, state="stopped")
                raise
            rest = left(self._read_json("plan.json", {"torrents": []}))
        if not rest:
            self.auto(on=False, state="done")
            return
        now = self._that_fit(rest)
        if not now:
            self.auto(state="full", checked=time.time())
            t.write("The disk is almost full: the plan goes on by itself when there is room.")
            return
        books = sum(x.get("archivos") or 0 for x in rest if x["btih"].lower() in set(now))
        self._download(t, 0, set(now))
        if t.stop.is_set():
            self.auto(on=False, state="stopped")
            return
        self._mark_sent(now)
        a = self.auto()
        self.auto(state="downloading", books=(a.get("books") or 0) + books, current=now, left=None, moved=time.time(), checked=time.time())

    def follow(self, task):
        """Every couple of minutes: is it time for the next part?"""
        while True:
            time.sleep(120)
            try:
                a = self.auto()
                if not a.get("on") or task.active:
                    continue
                if a.get("state") == "full":
                    rest = [x for x in (self._read_json("plan.json", None) or {}).get("torrents") or [] if x.get("btih") and x["btih"].lower() not in set(self.sent())]
                    if time.time() - (a.get("checked") or 0) < 1800 and not self._that_fit(rest):  # there is room again: now
                        continue
                else:
                    pend = dict(self._unfinished())
                    here, total = [h for h in a.get("current") or [] if h in pend], sum(pend.values())
                    if total != a.get("left"):
                        a = self.auto(left=total, moved=time.time())
                    # nearly done, or stuck for hours on torrents nobody shares now (they stay, in case someone comes back)
                    near = len(here) <= max(5, len(a.get("current") or []) // 10)
                    stuck = time.time() - (a.get("moved") or 0) > 3 * 3600 and len(pend) < 200
                    if not near and not stuck:
                        continue
                with contextlib.suppress(RuntimeError):  # another task started meanwhile
                    task.start("Seguir el plan", self.go_on)
            except Exception as e:  # noqa: BLE001 - no network or no qBittorrent now: next time
                self.auto(note=str(e)[:200])

    def ask(self, t, query):
        """Sends the rules to the catalog and waits for the plan."""
        tid, last = self._server("/api/plan", query)["trabajo"], ""
        while True:
            if t.stop.is_set():
                raise Stopped
            r = self._server(f"/api/job/{tid}", timeout=600)
            if r["estado"] == "listo":
                plan = r["resultado"]
                good = [x for x in plan["torrents"] if not x.get("btih") or core.torrent_id(x["btih"], x.get("magnet"))]
                if len(good) < len(plan["torrents"]):
                    t.write(f"The server sent {len(plan['torrents']) - len(good)} torrent(s) with a wrong id: skipped.")
                    plan["torrents"] = good
                return plan
            if r["estado"] == "error":
                raise RuntimeError(r.get("error"))
            line = f"  {r['estado']}: {r['leidos']:,} registros revisados, {r['elegidos']:,} elegidos"
            if line != last:
                t.write(line)
                last = line
            time.sleep(2)

    def calculate(self, t, packages, next_part=False):
        rules = self.final_rules()
        if not any(rules.values()):
            with contextlib.suppress(OSError):
                os.remove(self._path("plan.json"))  # do not leave an old plan in sight
            raise RuntimeError("No has elegido nada todavía: marca libros con «Quiero» o crea reglas.")
        t.write("Enviando tus reglas al servidor...")
        import motor_piezas as mp
        pieces = bool(self._config().get("piezas", True)) and mp.available() and not packages
        query = {"reglas": rules, "contenedores": packages, "piezas": pieces}
        if next_part:
            query["skip"] = self.sent()
        plan = self.ask(t, query)
        plan["reglas"] = rules
        plan["metodo"] = self._config().get("metodo_descarga")  # plans from older versions do not have it (see qbit_used)
        self._save_json("plan.json", plan)
        res = plan["resumen"]
        t.data = {"resumen": res, "torrents": [{k: v for k, v in x.items() if k not in ("claves", "libros")} for x in plan["torrents"][:200]]}
        t.write(f"Plan listo: {res['archivos']:,} archivos, {core.human(res['bytes'])}, {res['torrents']:,} torrents.")

    def summary(self):
        plan = self._read_json("plan.json", None)
        if not plan:
            return {}
        stale = plan.get("reglas") != self.final_rules()  # you changed rules or lists after it was made
        return {
            "resumen": plan.get("resumen"),
            "creado": plan.get("creado"),
            "desactualizado": stale,
            "auto": {k: v for k, v in self.auto().items() if k != "current"},
            "torrents": [{k: v for k, v in x.items() if k not in ("claves", "libros")}
                         for x in plan["torrents"][:200]],
            "libros": self.books(plan),
        }

    def books(self, plan):
        """plan_books(), kept while plan.json and listas.json do not change."""
        key = tuple(os.path.getmtime(self._path(n)) if os.path.exists(self._path(n)) else 0 for n in ("plan.json", "listas.json"))
        if self._books["key"] != key:
            wanted = self._read_json("listas.json", {}).get("quiero") or {}
            self._books.update(key=key, books=plan_books(plan, wanted))
        return self._books["books"]

    def stale(self):
        """There is no plan, or your rules or lists changed since it was made."""
        plan = self._read_json("plan.json", None)
        return not plan or plan.get("reglas") != self.final_rules()

    def check_and_send(self, t, n, packages):
        """The Download button. If the plan is not up to date it is made again, and the download goes on by itself. When
        it turns out to be very big, or whole packages come in, it stops there and the page asks: nobody saw that size."""
        if self.stale():
            for _ in range(3):  # you may mark another book while the catalog is looking
                t.data = {"step": "check"}
                self.calculate(t, packages)
                if not self.stale():
                    break
            plan = self._read_json("plan.json", {})
            res = plan.get("resumen") or {}
            torrents = [x for x in plan.get("torrents") or [] if x.get("btih")]
            size = sum(max(x.get("bytes_piezas") or 0, x.get("bytes") or 0) for x in (torrents[:n] if n else torrents))
            room = self._free_space()
            if t.stop.is_set() or not torrents:
                return None
            if (res.get("part") and not n) or (res.get("paquetes_incluidos") or {}).get("torrents") \
                    or size > self.ASK_FIRST or (room is not None and size > max(room, 1024 ** 3)):
                t.data = {"confirm": True}
                return None
            t.data = None
        return self.send(t, n)

    def send(self, t, n):
        plan = self._read_json("plan.json", {})
        part = (plan.get("resumen") or {}).get("part")
        if not part or n:  # it all fits in one go, or only the first N were asked for
            return self._download(t, n)
        if not self.auto().get("on"):
            prev, before = (plan["resumen"].get("previous_parts") or {}).get("books") or 0, self.auto()
            total = part["total_books"] + prev
            if before.get("state") == "stopped" and before.get("total") == total:  # it goes on where you stopped it
                prev = before.get("books") or prev
            self.auto(on=True, state="downloading", books=prev, total=total, note="",
                      packages=bool(plan["resumen"].get("paquetes_incluidos", {}).get("torrents")))
        self.go_on(t)
