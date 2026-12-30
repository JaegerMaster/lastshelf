# SPDX-License-Identifier: AGPL-3.0-or-later
"""Removing the extras together: only them, and what you share stays whole. With real torrents, that never leave this
computer: made-up files, 127.0.0.1 and no DHT."""
import hashlib
import os
import sys
import threading
import time
import unittest
from unittest.mock import Mock, patch

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]

import lastshelf  # noqa: E402
import motor_piezas as mp  # noqa: E402
from local_torrent import Base, LocalTorrent, wait  # noqa: E402


class RulesTest(Base):
    def test_a_book_that_a_rule_asked_for_later_is_not_offered(self):
        """1.5.0 marked it as an extra of a package, and the plan in sight is another part of what the rules ask for."""
        md5s, books = [c * 32 for c in "abcd"], {}
        for md5 in md5s:
            path = os.path.join(self.top, md5 + ".epub")
            with open(path, "w") as fh:
                fh.write("x")
            books[md5] = {"md5": md5, "regalo": True, "estado": "listo", "ruta_local": path, "tam": 1}
        engine = Mock(jobs={"h": {"libros": books}}, lock=threading.RLock())
        engine.extras = lambda: mp.Engine.extras(engine)
        lastshelf._ENGINE["m"] = engine
        lastshelf._MY["meta"].update({md5s[0]: {"titulo": "One", "autor": "Asimov, Isaac"}, md5s[1]: {"titulo": "Two", "autor": "Another"},
                                      md5s[2]: {"titulo": "Three", "autor": "Asimov, Isaac", "extension": "pdf"}})
        lastshelf.save_json("plan.json", {"torrents": [{"claves": ["e" * 32]}]})
        offered = lambda: {x["clave"] for x in lastshelf.extras_to_remove()}
        self.assertEqual(offered(), set(md5s))
        lastshelf.save_json("reglas.json", {"incluir": [{"autor": ["asimov"]}], "excluir": [{"formato": ["pdf"]}], "siempre": []})
        self.assertEqual(offered(), {md5s[1], md5s[2]})  # nothing is known of the last one: it stays


@unittest.skipUnless(mp.available(), "needs libtorrent")
class LooseFilesTest(LocalTorrent):
    def test_they_go_and_the_book_is_still_shared(self):
        self.ready_to_remove()
        extras, sizes = self.on_disk() - {self.chosen}, sum(x["tam"] for x in self.engine.extras())
        self.assertGreater(len(extras), 2)
        x = self.engine.extras()[1]  # one of them already has a readable name
        self.assertTrue(self.engine.rename(self.h, x["id"], "pack/A readable name.epub"))
        self.assertTrue(wait(lambda: "A readable name.epub" in self.on_disk() and self.files()[x["id"]]["nombre"].endswith(".epub")))
        self.assertEqual(lastshelf.extras_state(), {"n": len(extras), "bytes": sizes})
        self.seed.pause()  # nobody else has it now: if we broke it, it cannot be mended
        r = self.remove()
        self.assertEqual((r["removed"], r["kept"], r["bytes"]), (len(extras), 0, sizes))
        self.assertEqual(self.on_disk(), {self.chosen})
        self.assertTrue(self.somebody_gets_it())
        # closed and opened, and checked from scratch: the same, and they do not come back
        self.engine.close()
        self.open()
        self.assertTrue(wait(lambda: self.h in self.engine.applied))
        self.engine.handles[self.h].force_recheck()
        time.sleep(4)
        self.assertTrue(self.somebody_gets_it())
        self.assertEqual(self.on_disk(), {self.chosen})
        self.assertEqual(self.engine.handles[self.h].status().total_payload_download, 0)
        self.assertEqual(lastshelf.extras_state(), {"n": 0, "bytes": 0})
        # and if you ask for one, it is a book of yours like any other
        self.seed.resume()
        one = sorted(extras)[0]
        self.engine.add_files("x/pack.torrent", self.h, self.magnet, [one], [], self.books)
        self.assertTrue(wait(lambda: one in self.on_disk() and any(a["clave"] == one and a["estado"] == "listo" for a in self.files().values())))
        self.assertEqual(self.remove()["removed"], 0)
        self.assertEqual(self.on_disk(), {self.chosen, one})

    def test_what_is_yours_stays(self):
        self.ready_to_remove()
        xs = self.engine.extras()
        wanted, planned, edited, shared, chosen_later = xs[:5]
        lastshelf.save_json("listas.json", {"quiero": {wanted["clave"].upper(): "x"}})
        lastshelf.save_json("plan.json", {"torrents": [{"btih": self.h, "claves": [planned["clave"]]}]})
        lastshelf._MINE["m"] = Mock(paths=lambda: [shared["ruta"]])
        self.engine.add_files("x/pack.torrent", self.h, self.magnet, [chosen_later["clave"]], [], self.books)
        self.assertTrue(wait(lambda: not self.files()[chosen_later["id"]].get("extra")))
        self.assertTrue(wait(lambda: self.files()[chosen_later["id"]]["estado"] == "listo"))
        with open(edited["ruta"], "r+b") as fh:  # the same size, with a note of yours inside
            fh.write(b"mine")
        r = self.remove()
        self.assertEqual((r["removed"], r["kept"]), (len(xs) - 5, 1))
        self.assertEqual(self.on_disk(), {self.chosen} | {x["clave"] for x in (wanted, planned, edited, shared, chosen_later)})

    def test_without_the_second_copy_nothing_is_deleted(self):
        self.ready_to_remove()
        before = self.on_disk()
        with patch.object(self.engine, "_base", return_value=os.path.join(self.top, "nowhere")):  # the .parts is not there
            for x in [dict(x) for x in self.engine.extras()]:
                self.assertIsNone(self.engine.remove_extra(x["h"], x["id"]))
        self.engine.jobs[self.h]["todo"] = True  # the whole torrent is shared: they are part of it
        self.assertEqual(self.engine.extras(), [])
        self.assertIsNone(self.engine.remove_extra(self.h, next(i for i, a in self.files().items() if a.get("extra"))))
        self.assertEqual(self.on_disk(), before)


@unittest.skipUnless(mp.available(), "needs libtorrent")
class PackagesTest(Base):
    """The ones taken out of a package are in "Extras", and the package keeps its own pieces."""
    def setUp(self):
        super().setUp()
        with patch.object(mp.lt, "session", Mock()), patch.object(mp.Engine, "_loop", Mock()):
            self.engine = lastshelf._ENGINE["m"] = mp.Engine(os.path.join(self.top, "data"), self.books, log=Mock())
        self.h = "a" * 40
        self.engine.jobs[self.h] = {"ruta": "x/a.torrent", "magnet": "", "libros": {}}

    def book(self, text, folder="Extras", **more):
        md5 = hashlib.md5(text).hexdigest()
        path = os.path.join(self.books, folder, md5 + ".epub")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(text)
        self.engine.jobs[self.h]["libros"][md5] = {"md5": md5, "estado": "listo", "regalo": True, "ruta_local": path, "tam": len(text), **more}
        return path

    def test_only_the_extras_inside_their_folder(self):
        gone = [self.book(b"one"), self.book(b"two")]
        chosen, edited = self.book(b"three", regalo=False), self.book(b"four")
        outside, away = self.book(b"five", "Mine"), self.book(b"six", os.path.join("Extras", "..", "..", "other"))
        with open(edited, "wb") as fh:
            fh.write(b"changed")
        r = self.remove()
        self.assertEqual((r["removed"], r["kept"], r["bytes"]), (2, 3, 6))
        self.assertEqual([os.path.exists(p) for p in gone + [chosen, edited, outside, away]], [False, False, True, True, True, True])

    def test_they_do_not_come_back_unless_you_ask(self):
        path = self.book(b"one")
        md5 = os.path.basename(path)[:32]
        self.remove()
        books = self.engine.jobs[self.h]["libros"]
        self.assertEqual(books[md5]["estado"], "borrado")
        self.assertEqual((self.engine.ready_books(), self.engine.status()["torrents"][0]["libros"]), ([], 0))
        self.engine.handles[self.h] = hd = Mock()  # the catalog names it again: it is not taken out again
        hd.torrent_file().piece_length.return_value, hd.torrent_file().num_pieces.return_value = 10, 1
        hd.torrent_file().total_size.return_value = 10
        self.engine.have = lambda hd: [True]
        self.engine.neighbors = lambda path, ranges: [{"md5": md5}]
        self.engine._find_extras(self.h, hd)
        self.assertEqual(books[md5]["estado"], "borrado")
        self.engine._id = lambda *a: self.h
        self.engine.add({"ruta": "x/a.torrent", "btih": self.h, "magnet": "", "libros": [{"md5": md5, "inicio": 0, "fin": 3}]})
        self.assertEqual((books[md5]["estado"], books[md5].get("regalo")), ("esperando", None))

    def test_an_extra_that_is_asked_for_becomes_yours(self):
        path = self.book(b"one")
        md5 = os.path.basename(path)[:32]
        self.engine._id = lambda *a: self.h
        self.engine.add({"ruta": "x/a.torrent", "btih": self.h, "magnet": "", "libros": [{"md5": md5}]})
        self.assertEqual(self.remove()["total"], 0)
        self.assertTrue(os.path.exists(path))

    def test_a_link_to_another_place_is_not_followed(self):
        precious = os.path.join(self.top, "precious")
        os.makedirs(precious)
        path = self.book(b"one", os.path.join("Extras", "link"))
        real = os.path.join(precious, os.path.basename(path))
        os.replace(path, real)
        os.rmdir(os.path.dirname(path))
        if os.name == "nt":  # a junction does not need permission
            import _winapi
            _winapi.CreateJunction(precious, os.path.dirname(path))
            self.addCleanup(os.rmdir, os.path.dirname(path))  # the link, before the folder is cleaned
        else:
            os.symlink(precious, os.path.dirname(path))
        self.assertTrue(os.path.exists(path))
        self.assertEqual(self.remove()["removed"], 0)
        self.assertTrue(os.path.exists(real))

    def test_with_qbittorrent_there_is_nothing_to_remove(self):
        lastshelf._ENGINE["m"] = None
        with patch.object(lastshelf, "qbit_to_read", side_effect=AssertionError("it is not even asked")):
            self.assertEqual(lastshelf.extras_state(), {"n": 0, "bytes": 0})


if __name__ == "__main__":
    unittest.main()
