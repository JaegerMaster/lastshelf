# SPDX-License-Identifier: AGPL-3.0-or-later
"""A torrent you share whole is one entry, however many files it has, and the totals stay the same."""
import gzip
import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402
import motor_piezas  # noqa: E402

FILES = 120
PIECE, SIZE = 1000, 700
DONE, HALF, MINE = (hashlib.sha1(x).hexdigest() for x in (b"done", b"half", b"mine"))


def md5(torrent, i):
    return hashlib.md5(f"{torrent}{i}".encode()).hexdigest()


class Fake(BaseHTTPRequestHandler):
    """A small qBittorrent: two donated torrents (one complete, one half done) and one with a book of yours."""
    def log_message(self, *a):
        pass

    def do_POST(self):
        self.server.asked.append((self.path, dict(urllib.parse.parse_qsl(self.rfile.read(int(self.headers["Content-Length"])).decode()))))
        self.out("Ok.")

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q, what = dict(urllib.parse.parse_qsl(u.query)), u.path.split("/v2/")[1]
        self.server.asked.append((what, q.get("hash")))
        time.sleep(self.server.slow)
        if what == "app/version":
            return self.out("v5.0.2")
        if what == "torrents/info":
            return self.out(json.dumps([t for t in self.server.torrents if q.get("category") in (None, t["category"])]))
        if what == "torrents/files":
            return self.out(json.dumps(self.server.files[q["hash"]]))
        if what == "torrents/properties":
            return self.out(json.dumps({"piece_size": PIECE}))
        self.out("{}")

    def out(self, body):
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body.encode())


class WholeTorrentsTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.save = os.path.join(self.root, "downloads")
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        self.server.asked, self.server.slow, self.server.torrents, self.server.files = [], 0, [], {}
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        for h, name, cat, chosen, ready in ((DONE, "done", "lastshelf-donated", FILES, FILES), (HALF, "half", "lastshelf-donated", FILES, 50),
                                            (MINE, "mine", "lastshelf", 2, 1)):
            os.makedirs(os.path.join(self.save, name))
            self.server.files[h] = [{"index": i, "name": f"{name}/{md5(name, i)}.epub", "size": SIZE, "progress": int(i < ready),
                                     "priority": int(i < chosen), "piece_range": [i * SIZE // PIECE, ((i + 1) * SIZE - 1) // PIECE]} for i in range(FILES)]
            for i in range(ready):
                with open(os.path.join(self.save, name, md5(name, i) + ".epub"), "wb") as fh:
                    fh.write(b"x" * SIZE)
            self.server.torrents.append({
                "hash": h, "name": name, "category": cat, "progress": ready / chosen, "size": chosen * SIZE, "total_size": FILES * SIZE,
                "completed": ready * SIZE, "uploaded": 5, "state": "uploading", "dlspeed": 1, "upspeed": 2, "save_path": self.save,
                "content_path": os.path.join(self.save, name)})
        self.identified = []

        def server(route, body=None, **k):
            if route != "/api/identify":
                raise RuntimeError("closed")
            self.identified.append(body["claves"])
            return {k: {"md5": k, "titulo": "Title of " + k[:4], "autor": "Someone"} for k in body["claves"]}
        for name, value in {"DATA": os.path.join(self.root, "data"), "ask_server": server, "_FULL_CHECK": threading.Lock(),
                            "_QB_CACHE": {"books": None, "pieces": None, "whole": None, "dirty": False, "lock": threading.RLock()},
                            "_MY": {"rutas": set(), "meta": {}, "sin_ficha": {}, "servidor": None, "whole": []},
                            "_FILE_META": {"datos": None, "cambios": 0, "t": 0}, "_MD5S": {"datos": None, "cambios": 0, "t": 0},
                            "_OPEN": dict(lastshelf._OPEN, hash=None, files=[], meta={}, paths={}),
                            "_LIST": dict(lastshelf._LIST, json=None, hilo=None, t=0), "_QUICK": dict(lastshelf._QUICK, start=0),
                            "_QBIT_STATUS": dict(lastshelf._QBIT_STATUS, data=None, t=0, thread=None),
                            "_MY_PIECES": {"t": 0, "datos": [], "hilo": None, "listo": False}}.items():
            change = patch.object(lastshelf, name, value)
            change.start()
            self.addCleanup(change.stop)
        lastshelf.save_json("config.json", {"metodo_descarga": "qbittorrent", "qbit_url": "http://127.0.0.1:%d" % self.server.server_port,
                                            "servidor": "http://127.0.0.1:1", "extras": False})

    def asked(self, what):
        return [x[1] for x in self.server.asked if x[0] == what]

    def test_each_one_is_a_single_entry(self):
        books = lastshelf.my_books()[0]
        self.assertEqual({x["hash"] for x in books}, {MINE})  # only the books you chose
        whole = {x["name"]: x for x in lastshelf._MY["whole"]}
        self.assertEqual(set(whole), {"done", "half"})
        self.assertEqual([whole["half"][k] for k in ("files", "ready", "size", "down", "up")], [FILES, 50, FILES * SIZE, 1, 2])
        keys = [k for x in self.identified for k in x]
        self.assertEqual(sorted(keys), sorted(md5("mine", i) for i in range(2)))  # the catalog is not asked for their files
        # and they are not looked at one by one: no md5, no titles, no covers
        self.assertFalse([k for k in (lastshelf._MD5S["datos"] or {}) if "done" in k or "half" in k])
        self.assertEqual(set(lastshelf._MY["con_tapa"]), {md5("mine", 0)})

    def test_the_quick_list_does_not_ask_for_their_files(self):
        lastshelf._my_books(quick=True)
        self.assertEqual(self.asked("torrents/files"), [MINE])
        self.assertEqual([x["files"] for x in lastshelf._MY["whole"]], [None, None])

    def test_their_files_are_counted_only_once(self):
        lastshelf.my_books()
        lastshelf._QB_CACHE.update(books=None, whole=None, pieces=None)  # the app is closed and opened again
        self.server.asked.clear()
        lastshelf.my_books()
        lastshelf._how_much_we_share()
        self.assertEqual(self.asked("torrents/files"), [])
        self.assertNotIn(md5("done", 0), open(lastshelf.data_path("qbit_whole.json")).read())

    def test_the_totals_do_not_change(self):
        lastshelf.my_books()
        # as it was counted before: file by file
        ready = sum(f["priority"] > 0 and f["progress"] >= 1 for fs in self.server.files.values() for f in fs)
        self.assertEqual(lastshelf._how_much_we_share(), {"books": ready, "torrents": 3, "bytes": (FILES + 50 + 1) * SIZE})
        sent = []
        with patch.object(lastshelf, "_community_token", return_value="x"), \
                patch.object(lastshelf, "community", side_effect=lambda r, b=None: sent.append(b) or {"ranking": True}):
            lastshelf._guardian_beat()
        self.assertEqual(sent[-1]["books"], ready)
        self.assertEqual(sorted(sent[-1]["torrents"]), sorted([t["hash"], t["completed"]] for t in self.server.torrents))
        # of the pieces you keep, the ones of the finished files
        have = {x["btih"]: x["rangos"] for x in lastshelf.my_pieces()}
        self.assertEqual(have, {DONE: [[0, FILES * SIZE // PIECE - 1]], HALF: [[0, (50 * SIZE - 1) // PIECE]], MINE: [[0, 0]]})

    def test_files_that_are_not_on_this_computer_are_not_counted_as_verified(self):
        for t in self.server.torrents:
            t["content_path"] = t["save_path"] = os.path.join(self.root, "elsewhere")
        lastshelf.my_books()
        sent = []
        with patch.object(lastshelf, "_community_token", return_value="x"), \
                patch.object(lastshelf, "community", side_effect=lambda r, b=None: sent.append(b) or {"ranking": True}):
            lastshelf._guardian_beat()
        self.assertEqual(sent[-1]["books"], 0)

    def test_they_are_not_books_of_your_folders(self):
        with open(os.path.join(self.save, "Loose - Someone.epub"), "wb") as fh:
            fh.write(b"a loose book")
        lastshelf.save_json("carpetas.json", [self.save])
        found = {x["archivo"] for x in lastshelf.my_books()[0] if x["origen"] == "carpeta"}
        self.assertEqual(found, {"Loose - Someone.epub"})
        # a torrent without a folder of its own leaves its files next to yours
        for t, name in zip(self.server.torrents, ("done", "half")):
            t["content_path"] = t["save_path"] = os.path.join(self.save, name)
            for f in self.server.files[t["hash"]]:
                f["name"] = f["name"].split("/")[1]
        found = {x["archivo"] for x in lastshelf.my_books()[0] if x["origen"] == "carpeta"}
        self.assertEqual(found, {"Loose - Someone.epub"})

    def test_one_that_you_adopted_keeps_your_books_in_the_list(self):
        lastshelf.my_books()
        for f in self.server.files[MINE]:
            f.setdefault("before", f["priority"])
        lastshelf.seed_whole("magnet:?xt=urn:btih:" + MINE, MINE)
        self.assertEqual(self.server.asked[-1][0], "/api/v2/torrents/filePrio")
        self.server.torrents[2].update(size=FILES * SIZE, progress=1 / FILES)
        for f in self.server.files[MINE]:
            f["priority"] = 1
        books = lastshelf.my_books()[0]
        self.assertEqual({x["clave"] for x in books}, {md5("mine", 0), md5("mine", 1)})
        self.assertIn("mine", {x["name"] for x in lastshelf._MY["whole"]})
        self.assertEqual(lastshelf._how_much_we_share()["books"], FILES + 50 + 1)

    def test_its_files_come_by_pages_when_you_open_it(self):
        lastshelf.my_books()
        self.identified.clear()
        first = lastshelf.whole_files(DONE)
        self.assertEqual((len(first["files"]), first["pages"], first["total"], first["no_title"]), (50, 3, FILES, 50))
        self.assertEqual(len(lastshelf.whole_files(DONE, 2)["files"]), 20)
        self.assertEqual(self.identified, [])
        titled = lastshelf.whole_files(DONE, 0, "", True)
        self.assertEqual([len(x) for x in self.identified], [50])  # only the ones you are looking at
        self.assertTrue(titled["files"][0]["libro"]["titulo"].startswith("Title of"))
        self.assertEqual([x["clave"] for x in lastshelf.whole_files(DONE, 0, md5("done", 7)[:12])["files"]], [md5("done", 7)])
        self.assertTrue(os.path.isfile(lastshelf.path_of_id(first["files"][0]["id"])))  # to read it, save it or show it
        with self.assertRaises(RuntimeError):
            lastshelf.whole_files("0" * 40)

    def test_the_page_can_ask_for_its_files(self):
        web = ThreadingHTTPServer(("127.0.0.1", 0), lastshelf.Local)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        self.addCleanup(web.server_close)
        self.addCleanup(web.shutdown)
        url = f"http://127.0.0.1:{web.server_address[1]}/api/library/files?torrent={DONE}&page=0&q="
        with urllib.request.urlopen(url, timeout=20) as r:
            self.assertEqual(json.load(r), json.loads(json.dumps(lastshelf.whole_files(DONE, 0, "", False))))

    def test_an_unchanged_list_is_not_sent_again(self):
        lastshelf.my_books()
        first = json.loads(lastshelf.book_list(True))
        while lastshelf.list_state()["revisando"]:
            time.sleep(0.02)
        now = json.loads(lastshelf.book_list())
        self.assertEqual(len(now["whole"]), 2)
        again = lastshelf.book_list(False, str(now["v"]))
        self.assertTrue(json.loads(again)["same"])
        self.assertNotIn(b"libros", again)
        self.assertIn(b"libros", lastshelf.book_list(False, str(first["v"] - 1)))

    def test_what_older_versions_remembered_of_their_files_is_let_go(self):
        old = {f"{i:032x}": {"titulo": "old"} for i in range(6000)}
        lastshelf.save_json("fichas.json", {"servidor": "http://127.0.0.1:1", "fichas": old, "sin_ficha": {}})
        lastshelf.save_json("md5s.json", {os.path.join(self.save, "done", f"{i}.epub") + "|1|1": "a" * 32 for i in range(6000)})
        with open(lastshelf.data_path("qbit_files.json"), "w") as fh:
            fh.write("{}")
        lastshelf.my_books()
        self.assertEqual(set(lastshelf.read_json("fichas.json", {})["fichas"]), {md5("mine", 0), md5("mine", 1)})
        self.assertFalse(os.path.exists(lastshelf.data_path("qbit_files.json")))
        lastshelf.file_md5(os.path.join(self.save, "mine", md5("mine", 0) + ".epub"))
        lastshelf.my_books()
        self.assertLess(len(lastshelf.read_json("md5s.json", {})), 5)

    def test_a_slow_qbittorrent_does_not_make_the_page_wait(self):
        self.assertEqual(len(lastshelf.qbit_status(5)["torrents"]), 3)
        self.server.slow = 0.5
        start = time.time()
        self.assertEqual(len(lastshelf.qbit_status(0.1)["torrents"]), 3)  # the last known state
        self.assertLess(time.time() - start, 0.4)
        lastshelf.forget_qbit_status(DONE)  # you removed it: the answer that was on its way does not bring it back
        del self.server.torrents[0]
        time.sleep(3.5)
        self.assertEqual({x["hash"] for x in lastshelf._QBIT_STATUS["data"]["torrents"]}, {HALF, MINE})

    def test_big_answers_go_compressed(self):
        web = ThreadingHTTPServer(("127.0.0.1", 0), lastshelf.Local)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        self.addCleanup(web.server_close)
        self.addCleanup(web.shutdown)
        url = "http://127.0.0.1:%d/" % web.server_port
        plain = urllib.request.urlopen(url, timeout=10).read()
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept-Encoding": "gzip"}), timeout=10) as r:
            packed = r.read()
        self.assertEqual(gzip.decompress(packed), plain)
        self.assertLess(len(packed), len(plain) / 2)


class JsonStepsTest(unittest.TestCase):
    def test_it_is_the_same_json(self):
        for x in ({}, [], {"a": 1}, {"a": {}, "b": []}, list(range(2500)), {str(i): {"é": i} for i in range(2500)},
                  {"s": "x", "big": {str(i): i for i in range(1001)}, "z": [1], "l": [[i] for i in range(3000)]}, [list(range(1500)), 2]):
            self.assertEqual(json.loads("".join(lastshelf.json_steps(x))), x)


@unittest.skipUnless(motor_piezas.lt, "libtorrent is needed")
class OwnEngineTest(unittest.TestCase):
    def test_a_whole_torrent_is_a_single_entry(self):
        lt = motor_piezas.lt
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root, True)
        source = os.path.join(root, "shared", "whole")
        os.makedirs(source)
        for i in range(40):
            with open(os.path.join(source, md5("whole", i) + ".epub"), "wb") as fh:
                fh.write(bytes([i]) * 1000)
        fs = lt.file_storage()
        lt.add_files(fs, source)
        made = lt.create_torrent(fs, 16384)
        lt.set_piece_hashes(made, os.path.dirname(source))
        info = lt.torrent_info(lt.bdecode(lt.bencode(made.generate())))
        h = str(info.info_hashes().v1)
        layout = motor_piezas._Layout(info)
        self.assertEqual(len(list(layout)), info.num_files())
        with self.assertRaises(IndexError):
            layout[len(layout)]

        class Handle:
            is_valid = staticmethod(lambda: True)
            calls = 0

            def file_progress(self, _):
                Handle.calls += 1
                return [x[1] for x in layout]

            def status(self):
                return unittest.mock.Mock(total_wanted=40000, total_wanted_done=40000, num_pieces=info.num_pieces(), is_seeding=True,
                                          download_rate=0, upload_rate=7, all_time_upload=9, has_metadata=True)
        m = motor_piezas.Engine.__new__(motor_piezas.Engine)
        m.lock, m.handles, m.layouts, m.counts, m.faults = threading.RLock(), {h: Handle()}, {}, {}, {}
        m.key_of, m.packages_dir = lastshelf.core.key_of, root
        m.jobs = {h: {"ruta": "external/whole.torrent", "todo": True, "donado": True, "carpeta": os.path.dirname(source), "libros": {}, "archivos": {}}}
        self.assertIsInstance(m._layout(h, info), motor_piezas._Layout)
        whole = []
        self.assertEqual(lastshelf.library.from_engine(unittest.mock.Mock(ready_books=lambda: [], files=m.files, whole=m.whole), whole), [])
        self.assertEqual([(x["files"], x["ready"], x["_books"], x["progress"], x["_root"]) for x in whole], [(40, 40, 40, 1, os.path.normpath(source))])
        m.whole()
        m._count_complete(h, m.jobs[h], m.handles[h])
        self.assertEqual(Handle.calls, 1)  # nothing new: it is not gone through again
        self.assertEqual(len(m.whole_files(h)), 40)
        self.assertEqual(m.totals(), [(h, 40, 40000)])


if __name__ == "__main__":
    unittest.main()
