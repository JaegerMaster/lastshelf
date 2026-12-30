# SPDX-License-Identifier: AGPL-3.0-or-later
"""The library's torrents that you already shared in qBittorrent by yourself: recognised here, never changed, and the
server never hears about anything else you have."""
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402

PLANNED, NAMED, IMPOSTOR, SECRET, STOPPED, OURS, TWICE = (c * 40 for c in "abcdef9")
AACID = "zlib3_files__20240101T000000Z--20240102T000000Z"
MAP = {"fecha": "", "grupos": [["aacid/zlib3_files", 0, 2], ["external/libgen_li_fic", 2, 1], ["external/libgen_rs_fic", 3, 1]],
       "celdas": [[2, 3.0, 0, 0, AACID], [2, 7.0, 0, 0, "zlib3_files__20250101T000000Z"], [1, 1.0, 0, 0, "f_1000"], [9, 1.0, 0, 0, "f_1000"]]}


def torrent(h, name, size, **more):
    return dict({"hash": h, "name": name, "total_size": size, "size": size, "completed": size, "progress": 1, "state": "stalledUP",
                 "category": "mine", "save_path": "/x", "content_path": "/x/" + name, "uploaded": 7}, **more)


class Qbittorrent:
    """Only answers what is read: anything that changes something fails."""
    version = "v5.0.2"
    torrents = [torrent(PLANNED, "another name inside", 5 * 10**9), torrent(NAMED, "annas_archive_data__aacid__" + AACID, 3 * 10**9),
                torrent(IMPOSTOR, "zlib3_files__20250101T000000Z", 7 * 10**9), torrent(SECRET, "My private things", 2 * 10**9),
                torrent(STOPPED, AACID, 3 * 10**9, state="stoppedUP"), torrent(OURS, AACID, 3 * 10**9, category="lastshelf-donated"),
                torrent(TWICE, "f_1000", 10**9)]

    def get(self, path):
        if "torrents/info" in path:
            cat = re.search(r"category=([\w-]+)", path)
            return json.dumps([t for t in self.torrents if not cat or t["category"] == cat.group(1)])
        if "torrents/files" in path:
            return json.dumps([{"index": i, "name": f"x/{i}", "size": 1, "progress": 1, "priority": 1, "piece_range": [i, i]} for i in range(4)])
        if "properties" in path:
            return json.dumps({"piece_size": 10**6})
        raise AssertionError(path)

    def post(self, *a):
        raise AssertionError("it was going to change something")
    priority = start = stop = add = post


class OutsideTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        self.sent = []

        def server(route, body=None, **options):
            self.sent.append((route, json.dumps(body)))
            if route == "/api/c/map":
                return MAP
            if route.startswith("/api/c/map/"):  # the torrent that is in that place
                return [{"ruta": f"x/annas_archive_data__aacid__{AACID}.torrent", "btih": NAMED},
                        {"ruta": "x/zlib3_files__20250101T000000Z.torrent", "btih": "0" * 40}][int(route.rsplit("/", 1)[1])]
            return {"ranking": True, "torrents": [{"btih": PLANNED, "magnet": "magnet:?xt=urn:btih:" + PLANNED, "ruta": "a/b.torrent", "bytes": 9, "seeders": 1}]}
        for name, value in {"DATA": folder, "ask_server": server, "qbit_to_read": lambda: Qbittorrent(), "_MAP": {"by_name": {}, "next": 0, "lock": threading.Lock()},
                            "_OUTSIDE": {"t": 0, "ts": [], "lock": threading.Lock()}, "_MY_PIECES": {"t": 0, "datos": [], "hilo": None, "listo": False},
                            "_QB_CACHE": {"books": None, "pieces": None, "whole": None, "dirty": False, "lock": threading.RLock()},
                            "_ENGINE": dict(lastshelf._ENGINE, m=None), "_MINE": dict(lastshelf._MINE, m=None)}.items():
            change = patch.object(lastshelf, name, value)
            change.start()
            self.addCleanup(change.stop)
        lastshelf.save_json("plan.json", {"torrents": [{"btih": PLANNED, "ruta": "external/x/f_1.torrent"}]})
        lastshelf.save_json("comunidad.json", {"token": "tls_practice"})

    def stats(self, on, outside=None):
        lastshelf.save_json("config.json", {"estadisticas_anonimas": on, "stats_outside": on if outside is None else outside, "qbit_url": "http://127.0.0.1:1"})

    def nothing_else_was_said(self, *known):
        said = " ".join(route + body for route, body in self.sent)
        for h in {PLANNED, NAMED, IMPOSTOR, SECRET, STOPPED, TWICE} - set(known):
            self.assertNotIn(h, said)
        self.assertNotIn("private things", said)

    def test_with_the_stats_off_they_are_only_shown(self):
        self.stats(False)
        rows = {x["btih"]: x for x in lastshelf.my_pieces()}
        self.assertEqual({h for h, x in rows.items() if x.get("outside")}, {PLANNED, NAMED, IMPOSTOR})
        self.assertTrue(rows[PLANNED]["exact"])  # its id is in the plan
        self.assertFalse(rows[NAMED]["exact"])  # the same name and size: not enough to say it to anyone
        self.assertNotIn("outside", rows[OURS])
        self.assertEqual(rows[NAMED]["rangos"], [[0, 2999]])
        lastshelf.my_seeders()
        self.assertEqual(lastshelf._how_much_we_share()["torrents"], 1)
        lastshelf._guardian_beat()
        lastshelf._report_pieces("me")
        self.assertEqual({r for r, _ in self.sent}, {"/api/c/map", "/api/c/me", "/api/c/guardian", "/api/c/pieces"})
        self.assertEqual([t[0] for t in json.loads(dict(self.sent)["/api/c/pieces"])["torrents"]], [OURS])
        lastshelf._guardian_beat()
        said = [json.loads(b) for r, b in self.sent if r == "/api/c/guardian"]
        self.assertEqual([t[0] for t in said[-1]["torrents"]], [OURS])
        self.nothing_else_was_said()

    def test_with_the_stats_on_the_sure_ones_count(self):
        self.stats(True)
        lastshelf._confirm_outside(Qbittorrent())
        self.assertEqual(lastshelf.read_json("outside.json", {}), {NAMED: f"x/annas_archive_data__aacid__{AACID}.torrent", IMPOSTOR: ""})
        self.assertEqual({x["btih"] for x in lastshelf.my_pieces() if x.get("outside")}, {PLANNED, NAMED})
        self.assertEqual(lastshelf._how_much_we_share(), {"books": 12, "torrents": 3, "bytes": 11 * 10**9})
        lastshelf._guardian_beat()
        lastshelf._report_pieces("me")
        for route in ("/api/c/guardian", "/api/c/pieces"):
            self.assertEqual({t[0] for t in json.loads(dict(self.sent)[route])["torrents"]}, {OURS, PLANNED, NAMED})
        self.nothing_else_was_said(PLANNED, NAMED)
        asked = len(self.sent)
        lastshelf._confirm_outside(Qbittorrent())
        self.assertEqual(len(self.sent), asked)  # each one is confirmed only once

    def test_with_the_stats_on_they_wait_for_your_yes(self):
        """Whoever had the stats on before was never asked about these: without an answer, or with "no", they are not told."""
        self.stats(True, False)
        self.assertEqual(lastshelf.outside_question(), 3)
        for asked in (False, True):  # no answer yet; "no"
            lastshelf.save_json("config.json", dict(lastshelf.config(), stats_outside_asked=asked))
            self.sent.clear()
            lastshelf._MY_PIECES["t"] = 0
            lastshelf._confirm_outside(Qbittorrent())
            self.assertEqual(lastshelf._how_much_we_share(), {"books": 4, "torrents": 1, "bytes": 3 * 10**9})
            lastshelf._guardian_beat()
            lastshelf._report_pieces("me")
            for route in ("/api/c/guardian", "/api/c/pieces"):
                self.assertEqual([t[0] for t in json.loads(dict(self.sent)[route])["torrents"]], [OURS])
            self.assertFalse(set(lastshelf.my_seeders()["ask"]) - {OURS})
            self.nothing_else_was_said()
            self.assertFalse(any(r.startswith("/api/c/map/") for r, _ in self.sent))
            self.sent.clear()
            lastshelf._OUTSIDE["t"] = lastshelf._MY_PIECES["t"] = lastshelf._MAP["next"] = 0
            lastshelf._report_pieces("me")
            self.assertEqual([r for r, _ in self.sent], ["/api/c/pieces"])  # it does not even ask for the public map
        self.assertEqual(lastshelf.outside_question(), 0)  # only once
        self.stats(False, False)
        self.assertEqual(lastshelf.outside_question(), 0)
        self.stats(True, True)
        self.assertEqual(lastshelf.outside_question(), 0)

    def test_a_map_that_has_changed_is_not_believed(self):
        self.stats(True)
        with patch.dict(MAP, celdas=[MAP["celdas"][1], MAP["celdas"][0], *MAP["celdas"][2:]]):  # the places moved
            lastshelf._confirm_outside(Qbittorrent())
        self.assertEqual(lastshelf.read_json("outside.json", {}), {})

    def test_donate_space_does_not_give_them_again(self):
        for on in (False, True):
            self.stats(on)
            lastshelf._OUTSIDE["t"] = 0
            task = lastshelf.Task()
            with patch.object(lastshelf, "method", return_value="qbittorrent"):
                lastshelf.task_donate(task, 100)  # anything added would fail: post() does not exist here
            self.assertIn("No encontré torrents", task.log[-1])
            have = json.loads([b for r, b in self.sent if r == "/api/donate"][-1])["tengo"]
            self.assertEqual(have, [PLANNED, OURS] if on else [OURS])


if __name__ == "__main__":
    unittest.main()
