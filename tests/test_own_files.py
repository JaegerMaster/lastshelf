# SPDX-License-Identifier: AGPL-3.0-or-later
"""What you decided is not lost: damaged files, rules that say nothing and folders without a name."""
import glob
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402
from lastshelf_plans import Plans  # noqa: E402

A, B = "a" * 32, "b" * 32


class OwnFilesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = folder.name
        for name, value in (("DATA", self.data), ("ACCESS", {"usuario": "", "clave": ""})):
            change = patch.object(lastshelf, name, value)
            change.start()
            self.addCleanup(change.stop)
        server = ThreadingHTTPServer(("127.0.0.1", 0), lastshelf.Local)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.own = f"http://127.0.0.1:{server.server_port}"

    def ask(self, path, body=None):
        request = urllib.request.Request(self.own + path, json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return json.loads(e.read())

    def write(self, name, text):
        with open(os.path.join(self.data, name), "w", encoding="utf-8") as fh:
            fh.write(text)

    def want(self, md5):
        return self.ask("/api/lists", {"md5": md5, "lista": "quiero", "desc": "x"})

    def test_a_damaged_list_comes_back_from_the_copy_before(self):
        self.want(A)
        self.want(B)
        with open(os.path.join(self.data, "lists.json"), encoding="utf-8") as fh:
            whole = fh.read()
        for damage in (whole[:40], "", "\0" * 50, "[]", "null"):
            with self.subTest(damage=damage[:10]):
                self.want(A)
                self.want(B)
                self.write("lists.json", damage)
                self.assertIn(A, self.ask("/api/lists")["quiero"])
                self.assertIn(A, self.want(B)["quiero"])  # and nothing is written over
                kept = self.ask_damaged()
                self.assertEqual((kept["file"], kept["recovered"]), ("lists", True))
                with open(os.path.join(self.data, kept["kept"]), encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), damage)
                self.ask("/api/damaged", {})

    def ask_damaged(self):
        with patch.object(lastshelf, "ask_server", side_effect=RuntimeError("no catalog")):
            return self.ask("/api/info")["damaged"][-1]

    def test_damaged_without_a_copy_is_kept_and_said(self):
        self.write("lists.json", '{"want": {"' + A)  # as it comes from 1.5.0, that made no copies
        self.assertEqual(self.ask("/api/lists"), {"quiero": {}, "no_quiero": {}})
        kept = self.ask_damaged()
        self.assertFalse(kept["recovered"])
        self.assertTrue(os.path.exists(os.path.join(self.data, kept["kept"])))
        self.ask("/api/damaged", {})
        with patch.object(lastshelf, "ask_server", side_effect=RuntimeError("no catalog")):
            self.assertEqual(self.ask("/api/info")["damaged"], [])

    def test_a_slow_save_does_not_undo_another(self):
        """Checking the settings can wait a minute for qBittorrent: only the keys that were sent are saved after it."""
        lastshelf.save_json("config.json", {"servidor": "http://127.0.0.1:9", "estadisticas_anonimas": True})
        checking, go_on, check = threading.Event(), threading.Event(), lastshelf._check_settings

        def slow(c, before):
            if c["stats_outside_asked"] and not checking.is_set():
                checking.set()
                go_on.wait(20)
            check(c, before)
        with patch.object(lastshelf, "_check_settings", slow):
            page = threading.Thread(target=self.ask, args=("/api/config", {"stats_outside_asked": True}))
            page.start()
            self.assertTrue(checking.wait(20))
            self.ask("/api/config", {"estadisticas_anonimas": False, "metodo_descarga": "engine"})
            lastshelf.set_config(share_mine=True)
            go_on.set()
            page.join()
        c = lastshelf.config()
        self.assertEqual((c["estadisticas_anonimas"], c["metodo_descarga"], c["share_mine"], c["stats_outside_asked"]), (False, "engine", True, True))

    def test_folders_added_at_once(self):
        folders = [os.path.join(self.data, f"books{i}") for i in range(12)]
        for f in folders:
            os.makedirs(f)
        adding = [threading.Thread(target=self.ask, args=("/api/folders", {"carpeta": f})) for f in folders]
        for t in adding:
            t.start()
        for t in adding:
            t.join()
        self.assertEqual(sorted(lastshelf.read_json("carpetas.json", [])), sorted(folders))
        self.ask("/api/folders", {"carpeta": folders[0], "accion": "quitar"})
        self.assertEqual(len(lastshelf.read_json("carpetas.json", [])), 11)

    def test_several_damaged_at_once(self):
        """The notice names all of them, also the ones that nothing has read yet, and what comes later is not lost."""
        for name in ("lists", "rules", "folders", "community"):
            self.write(name + ".json", "{")
        every = {"lists", "rules", "folders", "community"}
        with patch.object(lastshelf, "ask_server", side_effect=RuntimeError("no catalog")):
            readers = [threading.Thread(target=self.ask, args=(x,)) for x in ("/api/lists", "/api/rules", "/api/info", "/api/lists", "/api/info")]
            for t in readers:
                t.start()
            for t in readers:
                t.join()
            told = self.ask("/api/info")["damaged"]
            self.assertEqual((len(told), {x["file"] for x in told}), (4, every))
            self.write("rules.json", "{")
            self.ask("/api/rules")
            self.ask("/api/damaged", {"kept": [x["kept"] for x in told]})  # the notice that was read is the one before
            self.assertEqual([x["file"] for x in self.ask("/api/info")["damaged"]], ["rules"])
        self.ask("/api/damaged", {})

    def test_the_other_files(self):
        for name, damage in (("config.json", "null"), ("config.json", "[]"), ("rules.json", "{"), ("folders.json", "{}"), ("community.json", "")):
            self.write(name, damage)
        self.assertEqual(lastshelf.config()["servidor"], lastshelf.DEFAULTS["servidor"])
        self.assertEqual(self.ask("/api/rules"), {"incluir": [], "excluir": [], "siempre": []})
        self.assertEqual(lastshelf.read_json("carpetas.json", []), [])
        self.assertEqual(lastshelf._community_token(), "")
        self.assertEqual(len(glob.glob(os.path.join(self.data, "*.bad-*"))), 4)
        self.write("lists.json", "{}")  # whole, and empty
        self.assertEqual(self.ask("/api/lists"), {"quiero": {}, "no_quiero": {}})

    def test_leaving_deletes_the_key_from_the_copy_too(self):
        lastshelf.save_json("comunidad.json", {"token": "one"})
        lastshelf.save_json("comunidad.json", {"token": "two"})
        self.ask("/api/community/leave", {})
        left = "".join(open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(self.data, "community*")))
        self.assertNotIn("one", left)
        self.assertNotIn("two", left)

    def test_a_rule_without_conditions_never_counts(self):
        saved = self.ask("/api/rules", {"incluir": [{"anio_min": None}, {"autor": []}, {}, {"autor": ["X"]}], "excluir": [{"titulo": ""}], "siempre": []})
        self.assertEqual(saved, {"incluir": [{"autor": ["X"]}], "excluir": [], "siempre": []})
        self.write("rules.json", '{"include": [{"anio_min": null}], "exclude": [], "always": []}')  # saved by 1.5.0
        plans = Plans.__new__(Plans)
        plans._read_json = lastshelf.read_json
        self.assertEqual(plans.final_rules()["incluir"], [])

    def test_a_folder_needs_its_whole_path(self):
        for text in ("", "  ", '""', ".", "books", "tests"):
            self.assertIn("ruta completa", self.ask("/api/folders", {"carpeta": text})["error"])
        self.assertEqual(lastshelf.read_json("carpetas.json", []), [])
        self.assertEqual(self.ask("/api/folders", {"carpeta": self.data})["carpetas"], [os.path.normpath(self.data)])
        self.write("folders.json", '["."]')  # added by 1.5.0 with the box empty: it can be taken away
        self.assertEqual(self.ask("/api/folders", {"carpeta": ".", "accion": "quitar"})["carpetas"], [])

    def test_settings_that_cannot_work_are_not_saved(self):
        base = {"metodo_descarga": "engine"}
        a_file = os.path.join(self.data, "a file")
        open(a_file, "w").close()
        for k, v in (("carpeta", "books"), ("carpeta", a_file), ("carpeta", os.path.join(a_file, "x")), ("carpeta_piezas", "books"), ("servidor", "ftp://x"), ("servidor", "https://")):
            with self.subTest(k=k, v=v):
                self.assertIn("error", self.ask("/api/config", dict(base, **{k: v})))
                self.assertEqual(lastshelf.config()[k], lastshelf.DEFAULTS[k])
        good = os.path.join(self.data, "new", "books")
        self.assertEqual(self.ask("/api/config", dict(base, carpeta=f' "{good}" ', servidor="one.example https://two.example/", qbit_url="localhost:7999")), {"ok": True})
        c = lastshelf.config()
        self.assertEqual((c["carpeta"], c["servidor"], c["qbit_url"]), (good, "https://one.example https://two.example/", "http://localhost:7999"))
        self.assertTrue(os.path.isdir(good))
        with patch.object(lastshelf, "_check_folder", side_effect=RuntimeError("unplugged")):  # what you did not change is not looked at
            self.assertEqual(self.ask("/api/config", {"nombres_legibles": False}), {"ok": True})
        # with qBittorrent the folder is the one of its own computer
        self.assertEqual(self.ask("/api/config", {"metodo_descarga": "qbittorrent", "carpeta": "/downloads/books"}), {"ok": True})

    def test_the_limit_of_donate_space_is_saved_alone(self):
        self.write("config.json", '{"server": "https://x.example"}')
        with patch.dict(os.environ, {"QBIT_URL": "http://from.docker:1"}):
            self.assertEqual(self.ask("/api/config", {"donar_gb": 250}), {"ok": True})
        self.assertEqual(lastshelf.read_json("config.json", {}), {"servidor": "https://x.example", "donar_gb": 250})


class PortTest(unittest.TestCase):
    """Another program in our port is not taken for a copy of the app."""
    def serve(self, handler):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_port

    def test_who_answers(self):
        class Other(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"<h1>another program</h1>")

            def log_message(self, *a):
                pass

        self.assertEqual(lastshelf._who_answers(self.serve(Other)), "other")
        with patch.object(lastshelf, "ACCESS", {"usuario": "", "clave": ""}):
            self.assertEqual(lastshelf._who_answers(self.serve(lastshelf.Local)), "ours")
        with patch.object(lastshelf, "ACCESS", {"usuario": "a", "clave": "b"}):
            self.assertEqual(lastshelf._who_answers(self.serve(lastshelf.Local)), "ours")


if __name__ == "__main__":
    unittest.main()
