# SPDX-License-Identifier: AGPL-3.0-or-later
"""What we ask of qBittorrent, with a small one of our own that only listens on this computer."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf_nucleo as core  # noqa: E402

ID, MD5 = "a" * 40, "b" * 32
PLAN = {"torrents": [{"btih": ID, "magnet": "magnet:?xt=urn:btih:" + ID, "ruta": "x/a.torrent", "claves": [MD5]}]}
FILES = [{"index": 0, "name": "t/other.epub", "size": 9}, {"index": 1, "name": f"t/{MD5}.epub", "size": 5}]


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.answer()

    def do_POST(self):
        self.answer(dict(urllib.parse.parse_qsl(self.rfile.read(int(self.headers["Content-Length"])).decode())))

    def answer(self, data=None):
        q, path, code, body = self.server, self.path.split("?")[0].split("/v2/")[1], 200, "Ok."
        inside = "SID=" + str(q.sid) in (self.headers.get("Cookie") or "")
        q.asked.append((path, data))
        if path == "auth/login":
            q.sid += 1
        elif not inside:
            code = 403
        elif path == "app/version":
            body = "v5.0.2"
        elif path == "torrents/info":
            body = json.dumps([{"hash": ID, "state": "downloading" if q.metadata else "metaDL", "category": q.category}] if q.has else [])
        elif path == "torrents/files":
            body = json.dumps([dict(f, **q.state.get(f["index"], {})) for f in FILES] if q.metadata else [])
        elif path == "torrents/add":
            q.has = True
        elif path == "torrents/filePrio" and q.refuse > 0:
            q.refuse, code = q.refuse - 1, 409
        self.send_response(code)
        if path == "auth/login":
            self.send_header("Set-Cookie", f"SID={q.sid}; path=/")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body.encode())


class Base(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        self.server.metadata, self.server.category, self.server.state = True, "lastshelf", {}
        self.server.asked, self.server.sid, self.server.has, self.server.refuse = [], 0, False, 0
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        core._SESSIONS.clear()

    def open(self):
        return core.QBit(f"http://127.0.0.1:{self.server.server_port}", "admin", "x")

    def asked(self, path):
        return [data for p, data in self.server.asked if p == path]


class QbittorrentTest(Base):
    def test_logs_in_once(self):
        for _ in range(5):
            self.assertEqual(self.open().version, "v5.0.2")
        self.assertEqual(len(self.asked("auth/login")), 1)
        self.server.sid += 1  # the session is over, for example because qBittorrent was closed
        self.assertEqual(self.open().version, "v5.0.2")
        self.assertEqual(len(self.asked("auth/login")), 2)

    def test_without_login_it_fails_as_always(self):
        with patch.object(self.server, "sid", -5), self.assertRaises(SystemExit):
            core.QBit(f"http://127.0.0.1:{self.server.server_port}", "", "")

    def add(self):
        log = []
        with patch.object(core.time, "sleep"):
            result = core.add_plan(PLAN, self.open(), log=log.append)
        return result, "\n".join(log)

    def test_only_your_book_is_marked(self):
        self.assertEqual(self.add()[0], (1, 0))
        self.assertEqual([(d["id"], d["priority"]) for d in self.asked("torrents/filePrio")], [("0", "0"), ("1", "1")])
        self.assertEqual(self.asked("torrents/stop"), [])

    def test_tries_again_if_it_refuses_once(self):
        self.server.refuse = 1
        self.assertEqual(self.add()[0], (1, 0))

    def test_stops_the_torrent_if_its_files_cannot_be_chosen(self):
        self.server.refuse = 99
        result, log = self.add()
        self.assertEqual(result, (0, 1))
        self.assertIn("error 409", log)
        self.assertEqual(self.asked("torrents/pause") or self.asked("torrents/stop"), [{"hashes": ID}])
        self.assertEqual(self.asked("torrents/start") + self.asked("torrents/resume"), [])

    def test_a_torrent_you_already_had_is_not_stopped(self):
        self.server.refuse, self.server.has = 99, True
        self.assertEqual(self.add()[0], (0, 1))
        self.assertEqual(self.asked("torrents/pause") + self.asked("torrents/stop"), [])


class LaterTest(Base):
    """A torrent without its list of files does not hold back the others, and its book is chosen when it comes."""
    def setUp(self):
        super().setUp()
        import lastshelf
        self.app, folder = lastshelf, tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        change = patch.multiple(lastshelf, DATA=folder.name, qbit=self.open, qbit_to_read=self.open, rename_qbit_files=Mock(), _choose_later=Mock(), _LATER={}, _ENGINE={"m": None})
        change.start()
        self.addCleanup(change.stop)
        lastshelf.save_json("listas.json", {"quiero": {MD5: "x"}})
        self.plan = dict(PLAN, reglas=lastshelf.PLANS.final_rules())
        lastshelf.save_json("plan.json", self.plan)

    def test_chosen_later(self):
        self.server.metadata, app = False, self.app
        self.assertEqual(app._choose(self.open(), self.plan, 0, lambda line: None), (0, 1))
        self.assertEqual(app.read_json("unchosen.json", []), [ID])
        app._LATER[ID] = (PLAN["torrents"][0], self.plan)
        app._choose_now()
        self.assertEqual(self.asked("torrents/filePrio"), [])  # still nothing to choose from
        self.server.metadata = True
        app._choose_now()
        self.assertEqual([(d["id"], d["priority"]) for d in self.asked("torrents/filePrio")], [("0", "0"), ("1", "1")])
        self.assertEqual((app._LATER, app.read_json("unchosen.json", [])), ({}, []))

    def test_removed_meanwhile(self):
        app = self.app
        for gone in ("the torrent", "the book"):
            app.save_json("unchosen.json", [ID])
            app._LATER[ID], self.server.has = (PLAN["torrents"][0], self.plan), gone == "the book"
            app.save_json("listas.json", {"quiero": {} if gone == "the book" else {MD5: "x"}})
            app._choose_now()
            self.assertEqual((app._LATER, self.asked("torrents/add"), self.asked("torrents/filePrio")), ({}, [], []))

    def test_a_book_you_take_out_stops(self):
        app, self.server.has = self.app, True
        app.save_json("listas.json", {"quiero": {}})
        self.server.state = {0: {"priority": 0}, 1: {"priority": 1, "progress": 1}}
        self.assertFalse(app.stop_book(MD5))  # it is ready: it stays
        self.server.state[1]["progress"] = 0.4
        self.server.category = "mine"
        self.assertFalse(app.stop_book(MD5))  # not ours
        self.assertEqual(self.asked("torrents/filePrio"), [])
        self.server.category = "lastshelf"
        app.save_json("reglas.json", {"siempre": [{"md5": [MD5]}]})
        with patch.object(app, "ask_server", return_value={}):
            self.assertEqual(app.stop_book(MD5), {"rule": True, "stays": None})  # a rule asks for it too
        self.assertEqual(self.asked("torrents/filePrio"), [])
        app.save_json("reglas.json", {})
        self.assertTrue(app.stop_book(MD5))
        self.assertEqual([(d["id"], d["priority"]) for d in self.asked("torrents/filePrio")], [("1", "0")])
        self.assertTrue(self.asked("torrents/pause"))
        self.assertEqual(self.asked("torrents/delete"), [])

    def test_another_book_of_the_torrent_goes_on(self):
        app, self.server.has = self.app, True
        app.save_json("listas.json", {"quiero": {}})
        self.server.state = {0: {"priority": 1, "progress": 0.2}, 1: {"priority": 1, "progress": 0.4}}
        self.assertTrue(app.stop_book(MD5))
        self.assertEqual(self.asked("torrents/pause") + self.asked("torrents/stop"), [])


if __name__ == "__main__":
    unittest.main()
