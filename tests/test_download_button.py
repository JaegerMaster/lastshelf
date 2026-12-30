# SPDX-License-Identifier: AGPL-3.0-or-later
"""Download is always on the page: on when something can be downloaded, and off, with the reason, when it cannot."""
import json
import re
import shutil
import subprocess
import unittest
from html import unescape

from lastshelf import ui_page

A, B, C, D = (c * 32 for c in "abcd")
T1, T2 = "1" * 40, "2" * 40
# the page's own code, with a document that accepts anything, painted with made-up answers of the app
PAGE = """
const nothing = new Proxy(function () {}, {get: (_, k) => k === Symbol.toPrimitive ? () => "" : k === Symbol.iterator ? function* () {} : k === "length" ? 0 : nothing,
  set: () => true, apply: () => nothing, construct: () => nothing, has: () => true});
const vm = require("vm"), input = JSON.parse(require("fs").readFileSync(0, "utf8"));
const box = {console, URL, URLSearchParams, Promise, setTimeout: () => 0, clearTimeout: () => 0, setInterval: () => 0, clearInterval: () => 0, requestAnimationFrame: () => 0,
  document: nothing, navigator: {language: "en"}, location: {hash: "#download", href: "", replace() {}}, history: nothing, matchMedia: () => nothing, addEventListener() {},
  localStorage: {getItem: () => null, setItem() {}}, sessionStorage: {getItem: () => null, setItem() {}}, ResizeObserver: nothing, IntersectionObserver: nothing,
  MutationObserver: nothing, CSS: nothing, fetch: () => new Promise(() => {})};
box.window = box.self = box; vm.createContext(box);
vm.runInContext(input.script + `;
globalThis.paint = s => {
  LANG = "en"; MOTOR_PROPIO = !s.qbittorrent; METODO = null; LISTAS = {quiero: s.want || {}, no_quiero: {}}; SLOW.lib.v = s.waiting ? undefined : {libros: s.library || []};
  SLOW.qbit.v = s.qbit; D.lista = s.tab || "quiero"; D.max = s.first || ""; D.opened = Date.now() - (s.seconds ?? 60) * 1000; D.errVisto = false;
  FAST = {rules: {incluir: s.rules || [], siempre: []}, plan: s.plan || {}, tarea: s.task || {}, cfg: {}, piezas: s.engine === false ? {disponible: false, torrents: []} : {disponible: true, torrents: s.torrents || [], sin_libro: s.missing || []}};
  try { paintD(); } catch (e) { if (!DD) throw e; }
  return llamadaD(filasLibros());
};`, box);
process.stdout.write(JSON.stringify(input.states.map(s => box.paint(s))));
"""


def plan(books, stale=False, torrents=None, **summary):
    ready = [b for b in books.values() if b["estado"] != "sin_torrent"]
    hashes = sorted({b["btih"] for b in ready})
    return {"libros": books, "desactualizado": stale, "torrents": torrents or [
        {"btih": h, "archivos": sum(b["btih"] == h for b in ready), "bytes": 1000, "bytes_piezas": 4000} for h in hashes],
        "resumen": {"archivos": len(ready), "torrents": len(hashes), "bytes": 1000, "bytes_piezas": 4000, **summary}}


def ready(btih=T1):
    return {"estado": "listo", "btih": btih, "bytes": 500, "ruta": "external/libgen_rs_fic/f_1.torrent", "coleccion": "x"}


def job(btih, md5s, have=10, want=10, **more):
    return dict({"btih": btih, "ruta": "external/libgen_rs_fic/f_1.torrent", "tengo_bytes": have, "quiero_bytes": want, "libros": len(md5s),
                 "listos": len(md5s) if have >= want else 0, "pares": 3, "bajada": 5, "libros_md5": md5s, "tipo": "archivos"}, **more)


@unittest.skipUnless(shutil.which("node"), "Node is needed to run the page's code")
class DownloadButtonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = ui_page().split(b"<script>\n", 1)[1].split(b"</script>", 1)[0].decode()

    def look(self, **state):
        r = subprocess.run(["node", "-e", PAGE], input=json.dumps({"script": self.script, "states": [state]}), capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        html = json.loads(r.stdout)[0]
        buttons = re.findall(r"<(?:button|a)\b([^>]*)>(.*?)</(?:button|a)>", html, re.S)
        found = [i for i, (attrs, _) in enumerate(buttons) if "data-d-bajar" in attrs]
        self.assertEqual(found, [len(buttons) - 1], "one Download button, and always the last one")
        clean = unescape(" ".join(re.sub(r"<[^>]+>", " ", html).split()))
        return "disabled" not in buttons[-1][0], clean, html

    def on(self, text, **state):
        ok, seen, html = self.look(**state)
        self.assertTrue(ok, seen)
        self.assertIn(text, seen)
        return html

    def off(self, text, **state):
        ok, seen, html = self.look(**state)
        self.assertFalse(ok, seen)
        self.assertIn(text, seen)
        return html

    def test_a_plan_made_only_with_rules(self):
        self.on("Download 2 books", rules=[{"autor": "x"}], plan=plan({A: ready(), B: ready()}))
        self.off("Your 2 books are on disk", rules=[{"autor": "x"}], plan=plan({A: ready(), B: ready()}),
                 torrents=[job(T1, [A, B])], library=[{"clave": m, "hash": T1} for m in (A, B)])

    def test_books_that_are_ready_while_others_download(self):
        self.on("Download 1 book", want={A: "a", B: "b"}, plan=plan({A: ready(), B: ready(T2)}), torrents=[job(T1, [A], have=5)])

    def test_everything_is_already_downloading(self):
        self.off("Everything you asked for is already downloading", want={A: "a"}, plan=plan({A: ready()}), torrents=[job(T1, [A], have=5)])

    def test_a_new_book_or_rule_does_not_take_it_away(self):
        self.on("Download 1 book", want={A: "a"})
        self.on("Download 2 books", want={A: "a", B: "b"}, plan=plan({A: ready()}, stale=True))
        self.on("Download", rules=[{"autor": "x"}], plan=plan({A: ready()}, stale=True))
        self.assertIn("data-d-buscar", self.on("Download", rules=[{"autor": "x"}]))

    def test_a_book_of_a_torrent_you_have_for_something_else(self):
        """Another book of it, or a block that you lend: this one was shown as shared, and nothing offered to download it."""
        for held in (job(T1, [A]), job(T1, [], donado=True, bloques_donados=1)):
            self.on("Download 1 book", want={B: "b"}, plan=plan({B: ready()}), torrents=[held])
        self.on("Download 1 book", want={B: "b"}, plan=plan({B: ready()}), qbittorrent=True, library=[{"clave": A, "hash": T1}],
                qbit={"torrents": [{"hash": T1, "name": "x", "size": 9, "progress": 1, "state": "uploading"}]})

    def test_a_book_of_a_whole_torrent_of_qbittorrent(self):
        """Its files are not in the list of books, but it brings all of them."""
        whole = {"hash": T1, "name": "x", "size": 9, "total_size": 9, "progress": 1, "state": "uploading", "donado": True, "whole": True}
        self.off("book is on disk", want={B: "b"}, plan=plan({B: ready()}), qbittorrent=True, qbit={"torrents": [whole]})
        # with only a block of it, not
        self.on("Download 1 book", want={B: "b"}, plan=plan({B: ready()}), qbittorrent=True, qbit={"torrents": [dict(whole, whole=False)]})

    def test_a_book_with_another_name_in_its_torrent(self):
        """Z-Library files are called by a number: the plan has them, but not which md5 they are."""
        p = plan({}, torrents=[{"btih": T1, "archivos": 1, "bytes": 9, "bytes_piezas": 9}], archivos=1)
        self.on("Download 1 book", want={A: "a"}, plan=p)

    def test_an_error_leaves_the_way_to_try_again(self):
        failed = {"nombre": "Descargar libros", "fin": "error", "log": ["ERROR: el disco no está listo"]}
        self.on("Something went wrong", want={A: "a"}, plan=plan({A: ready()}), task=failed)
        self.on("Something went wrong", want={A: "a"}, task=failed)
        self.off("There is nothing else to download", want={A: "a"}, plan=plan({A: ready()}), library=[{"clave": A}], task=dict(failed, nombre="Donar espacio"))

    def test_while_a_task_runs(self):
        running = {"activa": True, "nombre": "Calcular plan", "log": ["..."]}
        self.assertNotIn("starts by itself", self.off("Checking sources", want={A: "a"}, task=running))
        self.off("starts by itself", want={A: "a"}, task=dict(running, nombre="Descargar libros", datos={"step": "check"}))
        self.off("when this ends", want={A: "a"}, task=dict(running, nombre="Donar espacio"))

    def test_while_it_looks_at_what_you_have(self):
        state = {"want": {A: "a"}, "plan": plan({A: ready()}), "waiting": True}
        self.off("Checking your books", seconds=1, **state)
        self.on("Download 1 book", seconds=9, **state)  # with thousands of books it takes a while: not a reason to keep it off

    def test_what_downloads_is_not_there(self):
        self.off("pip install libtorrent", want={A: "a"}, plan=plan({A: ready()}), engine=False)
        self.off("own engine in Settings", want={A: "a"}, plan=plan({A: ready()}), qbittorrent=True, qbit={"error": "x"})

    def test_qbittorrent_answers_but_does_not_let_us_in(self):
        state = {"want": {A: "a"}, "plan": plan({A: ready()}), "qbittorrent": True}
        for error in ("qBittorrent rechazó el usuario/contraseña.", "qBittorrent rechazó el acceso: revisa usuario y contraseña en Ajustes.",
                      "qBittorrent rechazó el usuario/contraseña (o bloqueó tu IP por muchos intentos).", "qBittorrent rejected the username/password."):
            html = self.off("doesn't accept the username or password", qbit={"error": error}, **state)
            self.assertIn('href="#settings"', html)
        for code in (404, 500):
            html = self.off(f"answered with error {code}", qbit={"error": f"qBittorrent respondió con error {code}."}, **state)
            self.assertNotIn("Open it", html)
        self.off("doesn't answer", qbit={"error": "No encuentro qBittorrent en http://x. ¿Está abierto y con la interfaz web activada (Herramientas → Opciones → Interfaz web)?"}, **state)

    def test_while_it_checks_what_it_already_had(self):
        """After opening the app again: what it has would seem to go down."""
        html = self.off("Checking what you already had", want={A: "a"}, plan=plan({A: ready()}), torrents=[job(T1, [A], have=1, want=10, checking=True)])
        self.assertNotIn(" of ", re.sub(r"<[^>]+>", " ", html))

    def test_nobody_has_it_or_its_size_is_not_known_yet(self):
        for torrents, text in (([job(T1, [A], have=0, want=0, pares=0, bajada=0, listos=0)], "waiting for someone to connect"),
                               ([job(T1, [A], have=0, want=0, pares=0, bajada=0, listos=0), job(T2, [B], have=0, want=0, listos=0, empieza=True)], "waiting for someone to connect"),
                               ([job(T1, [A], have=0, want=0, pares=2, bajada=0, listos=0)], "Starting")):
            want = {k: "x" for t in torrents for k in t["libros_md5"]}
            html = self.off(text, want=want, plan=plan({k: ready(t["btih"]) for t in torrents for k in t["libros_md5"]}), torrents=torrents)
            self.assertNotIn("0 B", html)
        # and with something else ready to download, neither
        html = self.on("Download 1 book", want={A: "a", B: "b"}, plan=plan({A: ready(), B: ready(T2)}), torrents=[job(T1, [A], have=0, want=0, pares=0, bajada=0, listos=0)])
        self.assertNotIn("0 B of", html)

    def test_nothing_that_can_be_downloaded(self):
        self.off("Your list is empty")
        none = {"estado": "sin_torrent"}
        self.assertIn("data-d-buscar", self.off("in any torrent", want={A: "Title — x"}, plan=plan({A: none})))
        self.off("Change them in Rules", rules=[{"autor": "x"}], plan=plan({}))
        self.off("in any torrent", want={A: "Title — x"}, plan=plan({A: ready()}), missing=[T1])
        self.off("Turn on downloading by pieces", want={A: "a"}, plan=plan({}, contenedores={"archivos": 1}))
        self.off("without a torrent for now", want={A: "a"}, plan=plan({}))

    def test_a_plan_in_parts(self):
        auto = {"total": 900, "books": 300}
        state = {"rules": [{"autor": "x"}], "plan": plan({A: ready()}, part={"total_books": 900, "total_bytes": 9})}
        self.on("Download 1 book", **state)
        for name, on, text in (("downloading", True, "by itself"), ("full", True, "almost full"), ("done", False, "has been sent")):
            shown = dict(state, plan=dict(state["plan"], auto=dict(auto, state=name, on=on)), torrents=[job(T1, [A], have=5)])
            self.off(text, **shown)
        self.on("Download goes on from there", **dict(state, plan=dict(state["plan"], auto=dict(auto, state="stopped", on=False))))

    def test_it_is_there_in_the_other_list_too(self):
        self.on("What you mark", want={A: "a"}, plan=plan({A: ready()}), tab="no_quiero")
        self.assertNotIn("is off", self.look(want={A: "a"}, plan=plan({A: ready()}), tab="no_quiero")[1])
        self.off("Download is off now: Your list is empty.", tab="no_quiero")
        self.off("Download is off now: qBittorrent doesn't answer.", want={A: "a"}, plan=plan({A: ready()}), qbittorrent=True, qbit={"error": "x"}, tab="no_quiero")
        self.off("Download is off now: Everything you asked for is already downloading.", want={A: "a"}, plan=plan({A: ready()}), torrents=[job(T1, [A], have=5)], tab="no_quiero")

    def test_only_the_first_torrents(self):
        self.on("Download 1 book", want={A: "a", B: "b"}, plan=plan({A: ready(), B: ready(T2)}), first="1")


if __name__ == "__main__":
    unittest.main()
