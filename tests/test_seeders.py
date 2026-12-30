# SPDX-License-Identifier: AGPL-3.0-or-later
"""Today's seeders come from the public map, that is the same for everyone, and are matched on this computer."""
import os
import shutil
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402

MAP = {"fecha": "", "grupos": [["external/libgen_li_fic", 0, 2], ["external/libgen_rs_fic", 2, 1], ["aacid/zlib3_files", 3, 2]],
       "celdas": [[1, 1, 0, 0, "f_1000"], [4, 1, 0, 0, "f_2000"], [9, 1, 0, 0, "f_1000"], [2, 1, 0, 0, "zlib3_files__20240101T000000Z"],
                  [6, 1, 0, 0, "zlib3_records__20240101T000000Z"]]}


class SeedersTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        self.asked, self.down = [], False

        def server(route, body=None, **options):
            self.asked.append((route, options.get("headers")))
            if self.down:
                raise RuntimeError("no answer")
            return MAP
        kept = [("a", "f_1000.torrent", "external/libgen_li_fic/f_1000.torrent"), ("b", "f_1000.torrent", "external/libgen_rs_fic/f_1000.torrent"),
                ("c", "f_1000", ""), ("d", "f_2000", ""), ("e", "annas_archive_data__aacid__zlib3_files__20240101T000000Z.torrent", ""), ("f", "unknown.torrent", ""),
                ("g", "annas_archive_meta__aacid__zlib3_records__20240101T000000Z.torrent", ""), ("h", "Another name inside", "")]
        for name, value in {"DATA": folder, "ask_server": server, "_MAP": {"by_name": {}, "next": 0, "lock": threading.Lock()},
                            "_MY_PIECES": {"t": 0, "listo": True, "hilo": None, "datos": [{"btih": h, "nombre": n, "ruta": r} for h, n, r in kept]}}.items():
            change = patch.object(lastshelf, name, value)
            change.start()
            self.addCleanup(change.stop)
        lastshelf.save_json("comunidad.json", {"token": "tls_practice"})  # someone with a nickname

    def test_they_are_matched_here_with_one_request_that_says_nothing_about_you(self):
        r = lastshelf.my_seeders()
        self.assertEqual((r["seeders"]["a"], r["seeders"]["b"]), (1, 9))  # the same name in two collections: the path decides
        self.assertIsNone(r["seeders"]["c"])  # and without a path it is not guessed
        self.assertEqual([r["seeders"][k] for k in "defgh"], [4, 2, None, 6, None])
        self.assertEqual(r["ask"], [])  # the stats are off: the server is not asked for them one by one
        lastshelf.my_seeders()
        self.assertEqual(self.asked, [("/api/c/map", None)])

    def test_with_the_stats_on_the_unknown_ones_can_be_asked(self):
        lastshelf.save_json("config.json", {"estadisticas_anonimas": True})
        self.assertEqual(lastshelf.my_seeders()["ask"], ["c", "f", "h"])

    def test_the_path_of_the_plan_or_of_the_donation_helps(self):
        lastshelf.save_json("plan.json", {"torrents": [{"btih": "C", "ruta": "external/libgen_rs_fic/f_1000.torrent"}]})
        lastshelf.save_json("bloques_donados.json", {"h:0": {"de": 1, "via": "qbit", "bytes": 1, "ruta": "external/libgen_li_fic/f_2000.torrent"}})
        r = lastshelf.my_seeders()["seeders"]
        self.assertEqual((r["c"], r["h"]), (9, 4))

    def test_without_an_answer_the_last_map_stays_in_use(self):
        before = lastshelf.my_seeders()
        self.down, lastshelf._MAP["next"] = True, 0
        self.assertEqual(lastshelf.my_seeders(), before)
        lastshelf.my_seeders()
        self.assertEqual(len(self.asked), 2)  # and it is not asked again right away

    def test_the_torrents_of_a_book_are_found_by_their_path(self):
        self.assertEqual(lastshelf._seeders_on_map("", "external/libgen_rs_fic/f_1000.torrent"), 9)
        self.assertIsNone(lastshelf._seeders_on_map("", "external/other/f_2000.torrent"))  # the same name, another collection


if __name__ == "__main__":
    unittest.main()
