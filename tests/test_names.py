# SPDX-License-Identifier: AGPL-3.0-or-later
"""A book downloaded by our own engine ends with a readable name on the disk, by itself, and it is still shared."""
import os
import sys
import unittest
from unittest.mock import Mock, patch

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]

import lastshelf  # noqa: E402
import motor_piezas as mp  # noqa: E402
from local_torrent import LocalTorrent, wait  # noqa: E402


@unittest.skipUnless(mp.available(), "needs libtorrent")
class NamesTest(LocalTorrent):
    def setUp(self):
        catalog = lambda route, body=None, **o: {k: {"md5": k, "titulo": "Title " + k[:4], "autor": "Ann Author", "extension": "epub"} for k in body["claves"]}
        self.log = []
        for name, value in {"ask_server": catalog, "_log_engine": lambda x: self.log.append(str(x)), "qbit_to_read": lambda: None,
                            "_RENAMING": dict(lastshelf._RENAMING, pedido=False)}.items():
            change = patch.object(lastshelf, name, value)
            change.start()
            self.addCleanup(change.stop)
        super().setUp()

    def named(self):
        return [f for f in self.on_disk() if self.chosen[:4] in f and f != self.chosen]

    def test_the_name_on_the_disk(self):
        lastshelf._rename_soon()  # what the engine calls when a book is ready
        self.assertTrue(wait(self.named), self.log)
        name, = self.named()
        self.assertTrue(name.endswith(".epub") and "Title " + self.chosen[:4] in name, name)
        self.assertNotIn(self.chosen, self.on_disk())
        self.assertTrue(wait(lambda: all(os.path.exists(x["ruta"]) for x in self.engine.files())))
        self.assertTrue(self.somebody_gets_it())

    def test_the_button(self):
        said = []
        self.assertGreater(lastshelf.rename_all(said.append), 0)
        self.assertNotIn("ERROR", " ".join(said))
        self.assertTrue(wait(self.named))

    def test_an_error_is_said(self):
        with patch.object(self.engine, "files", Mock(side_effect=KeyError("x"))), patch.object(lastshelf.traceback, "print_exc"):
            lastshelf._rename_soon()
            self.assertTrue(wait(lambda: any("nombres legibles: KeyError" in x for x in self.log)), self.log)


if __name__ == "__main__":
    unittest.main()
