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
from http.server import ThreadingHTTPServer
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


if __name__ == "__main__":
    unittest.main()
