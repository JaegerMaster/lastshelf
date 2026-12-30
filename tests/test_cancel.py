# SPDX-License-Identifier: AGPL-3.0-or-later
"""A book taken out of the list while it comes: it stops, and nothing that is ready or that another book needs is touched."""
import hashlib
import os
import sys
import time
import unittest
from unittest.mock import Mock, patch

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]

from local_torrent import LOCAL, Base, lastshelf, mp, port, wait  # noqa: E402


@unittest.skipUnless(mp.available(), "needs libtorrent")
class CancelTest(Base):
    def setUp(self):
        super().setUp()
        lt, source = mp.lt, os.path.join(self.top, "source", "pack")
        os.makedirs(source)
        self.data, real = {}, lt.session
        for i in range(3):  # the pieces at their edges are shared
            data = os.urandom(3_000_001 + i)
            md5 = hashlib.md5(data).hexdigest()
            self.data[md5] = data
            with open(os.path.join(source, f"{i} {md5}.epub"), "wb") as fh:
                fh.write(data)
        self.a, self.b, self.c = self.data
        fs = lt.file_storage()
        lt.add_files(fs, source)
        made = lt.create_torrent(fs, 128 * 1024, lt.create_torrent.v1_only)
        lt.set_piece_hashes(made, os.path.dirname(source))
        info, p, number, ours = lt.torrent_info(made.generate()), lt.add_torrent_params(), port(), port()
        self.h, p.ti, p.save_path = str(info.info_hash()), info, os.path.dirname(source)
        self.seed = real({**LOCAL, "listen_interfaces": f"127.0.0.1:{number}"})
        self.seeding = self.seed.add_torrent(p)
        self.seeding.set_upload_limit(400_000)
        self.address = ("127.0.0.1", number)
        self.magnet = f"magnet:?xt=urn:btih:{self.h}&x.pe=127.0.0.1:{number}"
        with patch.object(lt, "session", lambda s: real({**s, **LOCAL, "listen_interfaces": f"127.0.0.1:{ours}"})):
            self.engine = mp.Engine(os.path.join(self.top, "data"), self.books, key_of=lastshelf.core.key_of, log=Mock())
        self.addCleanup(self.engine.close)
        lastshelf._ENGINE["m"] = self.engine

    def want(self, *keys):
        self.engine.add_files("x/pack.torrent", self.h, self.magnet, keys, [], self.books)

    def call(self):
        hd = self.engine.handles.get(self.h)
        if hd and not hd.status().num_peers:
            hd.connect_peer(self.address)
        return hd

    def bytes_of(self, key):
        """What is really on the disk of that book, or None without a file."""
        found = [os.path.join(d, f) for d, _, fs in os.walk(self.books) for f in fs if key in f]
        if not found:
            return None
        with open(found[0], "rb") as fh:
            return fh.read()

    def coming(self):
        return self.call() and self.engine.handles[self.h].status().total_wanted_done > 600_000

    def state(self, key):
        return next((a["estado"] for a in (self.engine.jobs[self.h].get("archivos") or {}).values() if a["clave"] == key), None)

    def test_the_only_book_stops_and_can_be_asked_for_again(self):
        self.want(self.a)
        self.assertTrue(wait(self.coming))
        self.assertTrue(lastshelf.stop_book(self.a))
        self.assertFalse(self.h in self.engine.jobs or self.h in self.engine.handles)
        self.assertTrue(wait(lambda: self.bytes_of(self.a) is None))
        self.assertFalse(lastshelf.stop_book(self.a))
        self.seeding.set_upload_limit(0)
        self.want(self.a)
        self.assertTrue(wait(lambda: self.call() and self.state(self.a) == "listo"))
        self.assertEqual(self.bytes_of(self.a), self.data[self.a])

    def test_the_neighbor_still_comes(self):
        self.want(self.a, self.b)
        self.assertTrue(wait(self.coming))
        self.assertTrue(lastshelf.stop_book(self.b))
        self.assertIn(self.bytes_of(self.b), (None,))
        self.seeding.set_upload_limit(0)
        self.assertTrue(wait(lambda: self.call() and self.state(self.a) == "listo"), self.engine.log.mock_calls)
        time.sleep(3)
        self.assertEqual(self.bytes_of(self.a), self.data[self.a])
        self.assertIsNone(self.bytes_of(self.b))  # it does not come back
        st = self.engine.handles[self.h].status()
        self.assertLess(st.total_wanted, 3_400_000)

    def test_a_ready_book_stays(self):
        self.seeding.set_upload_limit(0)
        self.want(self.a)
        self.assertTrue(wait(lambda: self.call() and self.state(self.a) == "listo"))
        self.assertFalse(lastshelf.stop_book(self.a))  # taking a ready book out of the list deletes nothing
        lastshelf.save_json("reglas.json", {"siempre": [{"md5": [self.a]}]})
        self.assertFalse(lastshelf.stop_book(self.a))  # and it does not say that it keeps coming
        lastshelf.save_json("reglas.json", {})
        self.seeding.set_upload_limit(400_000)
        self.want(self.b)
        self.assertTrue(wait(lambda: self.call() and self.state(self.b) == "bajando" and self.engine.handles[self.h].status().total_wanted_done > 3_400_000))
        self.assertTrue(lastshelf.stop_book(self.b))
        self.seeding.set_upload_limit(0)
        self.assertTrue(wait(lambda: self.call() and self.h in self.engine.applied and self.engine.handles[self.h].status().is_finished))
        self.assertEqual((self.state(self.a), self.bytes_of(self.a)), ("listo", self.data[self.a]))
        self.assertIsNone(self.bytes_of(self.b))

    def test_a_torrent_without_people_does_not_hold_back_the_task(self):
        task, begin = lastshelf.Task(), time.time()
        with patch.object(lastshelf, "engine_folder", lambda: self.books), patch.object(lastshelf, "_check_folder"):
            lastshelf._download_with_engine(task, [{"btih": self.h, "magnet": f"magnet:?xt=urn:btih:{self.h}", "ruta": "x/pack.torrent", "claves": [self.a]}])
        self.assertLess(time.time() - begin, 20)
        self.assertEqual(task.data, {"listos": 0, "pendientes": 1})
        self.assertIn(self.h, self.engine.jobs)  # and it goes on looking for people

    def test_a_book_that_a_rule_still_asks_for_goes_on(self):
        self.engine.add_files("x/pack.torrent", self.h, f"magnet:?xt=urn:btih:{self.h}", [self.a], [], self.books)
        known = {self.a: {"md5": self.a, "titulo": "T", "autor": "Asimov, Isaac", "idiomas": "en", "extension": "epub"}}
        by = lambda **r: {"incluir": [], "excluir": [], "siempre": [], **r}
        with patch.object(lastshelf, "ask_server", return_value=known) as server:
            for rules in (by(incluir=[{"autor": ["asimov"]}]), by(siempre=[{"md5": [self.a]}]), by(incluir=[{"autor": ["asimov"], "tamano_max_mb": 5}]),
                          by(incluir=[{"idioma": ["en"]}], excluir=[{"editorial": ["x"]}])):  # the size or the publisher are not known: in doubt, it goes on
                lastshelf.save_json("reglas.json", rules)
                self.assertEqual(lastshelf.stop_book(self.a), {"rule": True, "stays": None})
                self.assertEqual(self.engine.jobs[self.h]["pedido"]["claves"], [self.a])
            server.side_effect = RuntimeError("no network")
            lastshelf.save_json("reglas.json", by(incluir=[{"autor": ["somebody else"]}]))
            self.assertTrue(lastshelf.stop_book(self.a)["rule"])
            server.side_effect = None
            lastshelf.save_json("reglas.json", by(incluir=[{"autor": ["somebody else"]}, {"idioma": ["en"]}], excluir=[{"formato": ["epub"]}]))
            self.assertEqual(lastshelf.stop_book(self.a), {"stays": None, "whole": False})
        self.assertNotIn(self.h, self.engine.jobs)

    def test_before_the_list_of_files_comes(self):
        self.engine.add_files("x/pack.torrent", self.h, f"magnet:?xt=urn:btih:{self.h}", [self.a, self.b], [], self.books)
        self.assertTrue(lastshelf.stop_book(self.a))
        self.assertEqual(self.engine.jobs[self.h]["pedido"]["claves"], [self.b])
        self.assertTrue(lastshelf.stop_book(self.b))
        self.assertNotIn(self.h, self.engine.jobs)


if __name__ == "__main__":
    unittest.main()
