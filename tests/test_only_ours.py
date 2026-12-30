# SPDX-License-Identifier: AGPL-3.0-or-later
"""The app deletes only what it can prove that is its own unfinished work. The folder is looked at before and after."""
import contextlib
import hashlib
import json
import os
import sys
import threading
import time
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import Mock, patch

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]

from local_torrent import LOCAL, Base, lastshelf, mp, port, wait  # noqa: E402

SLOW, PIECE = 400_000, 1 << 20


@unittest.skipUnless(mp.available(), "needs libtorrent")
class OnlyOursTest(Base):
    def setUp(self):
        super().setUp()
        lt, self.source = mp.lt, os.path.join(self.top, "source", "pack")
        os.makedirs(self.source)
        self.data, self.names, self.real = [], [], lt.session
        for i in range(5):
            data = os.urandom(2_500_001 + i)
            self.data.append(data)
            self.names.append(f"{i} {hashlib.md5(data).hexdigest()}.epub")
            with open(os.path.join(self.source, self.names[i]), "wb") as fh:
                fh.write(data)
        self.keys = [hashlib.md5(d).hexdigest() for d in self.data]
        fs = lt.file_storage()
        lt.add_files(fs, self.source)
        made = lt.create_torrent(fs, PIECE, lt.create_torrent.v1_only)  # big pieces: each book shares its edges
        lt.set_piece_hashes(made, os.path.dirname(self.source))
        info, p, self.seed_port = lt.torrent_info(made.generate()), lt.add_torrent_params(), port()
        self.h, p.ti, p.save_path = str(info.info_hash()), info, os.path.dirname(self.source)
        self.seed = self.real({**LOCAL, "listen_interfaces": f"127.0.0.1:{self.seed_port}"})
        self.seeding = self.seed.add_torrent(p)
        self.seeding.set_upload_limit(SLOW)
        self.magnet = f"magnet:?xt=urn:btih:{self.h}&x.pe=127.0.0.1:{self.seed_port}"
        self.engine, self.round = None, 0
        self.addCleanup(lambda: self.engine and self.engine.close())
        self.fresh()

    def fresh(self, *there, folder=None):
        """Another folder and another engine, with those books already on the disk."""
        if self.engine:
            self.engine.close()
        self.round += 1
        self.books = folder or os.path.join(self.top, f"books{self.round}")
        os.makedirs(os.path.join(self.books, "pack"), exist_ok=True)
        for i in there:
            self.put(i, self.data[i])
        with open(os.path.join(self.books, "notes.txt"), "w") as fh:
            fh.write("mine")
        self.open(f"data{self.round}")

    def open(self, data):
        self.where, ours = os.path.join(self.top, data), port()
        with patch.object(mp.lt, "session", lambda s: self.real({**s, **LOCAL, "listen_interfaces": f"127.0.0.1:{ours}"})):
            self.engine = mp.Engine(self.where, self.books, key_of=lastshelf.core.key_of, log=Mock())
        lastshelf._ENGINE["m"] = self.engine

    def put(self, i, data):
        with open(os.path.join(self.books, "pack", self.names[i]), "wb") as fh:
            fh.write(data)

    def look(self):
        """{name: md5} of everything in the folder, without the pieces that libtorrent keeps apart."""
        out = {}
        for d, _, fs in os.walk(self.books):
            for f in fs:
                if not f.endswith(".parts"):
                    with open(os.path.join(d, f), "rb") as fh:
                        out[f] = hashlib.md5(fh.read()).hexdigest()
        return out

    def want(self, *which):
        self.engine.add_files("x/pack.torrent", self.h, self.magnet, [self.keys[i] for i in which], [], self.books)

    def whole(self, donated=False):
        self.engine.add_whole("x/pack.torrent", self.h, self.magnet, self.books, donated=donated)

    def listed(self):
        """Until the list of files is here."""
        def ask():
            hd = self.engine.handles.get(self.h)
            if hd and not hd.status().num_peers:
                hd.connect_peer(("127.0.0.1", self.seed_port))
            return self.h in self.engine.layouts
        end = time.time() + 30
        while not ask():
            self.assertLess(time.time(), end)
            time.sleep(0.01)

    def wanted(self):
        self.listed()
        return self.engine.handles[self.h].status().total_wanted_done

    def settled(self):
        time.sleep(1.5)  # what has to be deleted is deleted a moment later
        return self.look()

    def both(self, there, act, moments=(0, 0.2, 1)[:: 1 if os.environ.get("SLOW_TESTS") else 2]):
        for moment in moments:
            with self.subTest(moment=moment, there=there):
                self.fresh(*there)
                before = self.look()
                act(moment)
                after = self.settled()
                self.assertEqual({k: after.get(k) for k in before}, before)
                yield set(after) - set(before)

    def test_x_on_a_book_that_was_there(self):
        for there, others in (((1,), ()), ((0, 1), (0, 2)), ((0, 1, 2, 3, 4), (3,))):
            def act(moment):
                self.want(1, *others)
                self.listed()
                time.sleep(moment)
                r = lastshelf.stop_book(self.keys[1])
                if r:  # with all its neighbors it can be ready already, and then there is nothing to stop
                    self.assertEqual((os.path.normcase(r["stays"]), r["whole"]), (os.path.normcase(os.path.join(self.books, "pack")), True))
            for _ in self.both(there, act):
                pass

    def test_stop_sharing_what_was_there(self):
        for there in ((1, 2), (0, 1, 2, 3, 4)):
            for add in (lambda: self.want(*there), self.whole, lambda: self.whole(True)):
                def act(moment):
                    add()
                    self.listed()
                    time.sleep(moment)
                    self.engine.remove(self.h)
                for new in self.both(there, act):
                    self.assertFalse(new)  # and what the app had begun is gone

    def page(self):
        """Asks the app as the page does."""
        srv = ThreadingHTTPServer(("127.0.0.1", 0), lastshelf.Local)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def ask(path, body):
            req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
            with patch.object(lastshelf, "engine", return_value=self.engine), urllib.request.urlopen(req) as r:
                return json.loads(r.read())
        return ask

    def test_a_torrent_lent_with_1_5_0(self):
        """Nobody wrote down which files it made: they stay. It is said before, with the size, and they are not books of yours."""
        ask, pack, stays = self.page(), lambda: os.path.join(self.books, "pack"), lambda: ask("/api/pieces/stays", {"btihs": [self.h]})
        self.seeding.set_upload_limit(0)
        for old, there, at_once in ((True, (), False), (True, (), True), (False, (), True), (False, (3,), False)):
            with self.subTest(old=old, there=there, at_once=at_once):
                self.fresh(*there)
                lastshelf.save_json("carpetas.json", [])
                self.whole(True)
                self.assertTrue(wait(lambda: self.wanted() and self.engine.jobs[self.h].get("completo")))
                time.sleep(1)
                before = self.look()
                self.engine.close()
                state = os.path.join(self.where, "piezas.json")
                with open(state, encoding="utf-8") as fh:
                    jobs = json.load(fh)
                if old:
                    jobs[self.h].pop("propios")
                    jobs[self.h].pop("propio_parts")
                    with open(state, "w", encoding="utf-8") as fh:
                        json.dump(jobs, fh)
                with patch.object(mp.Engine, "_loop", lambda e: None) if at_once else contextlib.nullcontext():
                    self.open(os.path.basename(self.where))  # at once: the engine has not looked at its torrents yet
                if not at_once:
                    self.assertTrue(wait(lambda: self.h in self.engine.applied))
                staying = range(5) if old else there
                told = stays()
                self.assertEqual((told["n"], told["bytes"], told["deletes"]), (bool(staying), sum(len(self.data[i]) for i in staying), not old))
                self.assertEqual(told["folder"] and os.path.normcase(told["folder"]), os.path.normcase(pack()) if staying else None)
                answer = ask("/api/pieces/remove", {"btih": self.h})
                self.assertEqual(answer["carpeta"] and os.path.normcase(answer["carpeta"]), os.path.normcase(pack()) if staying else None)
                self.assertEqual(self.settled(), {k: v for k, v in before.items() if k == "notes.txt" or int(k[0]) in staying})
                self.assertEqual(lastshelf.read_json("carpetas.json", []), [])

    def test_the_button_that_removes_the_torrent(self):
        """By the same call that the page makes."""
        ask = self.page()
        for there, wanted, moment in (((1,), (1,), 0), ((1,), (1,), 1), ((1, 3), (0, 1), 1)):
            self.fresh(*there)
            before = self.look()
            self.want(*wanted)
            self.listed()
            time.sleep(moment)
            answer = ask("/api/pieces/remove", {"btih": self.h})
            self.assertEqual(os.path.normcase(answer["carpeta"]), os.path.normcase(os.path.join(self.books, "pack")))
            self.assertIn(os.path.join(self.books, "pack"), lastshelf.read_json("carpetas.json", []))  # still in My books
            self.assertEqual(self.settled(), before)

    def test_killed_just_after_the_readable_name(self):
        """The file has its new name, and piezas.json is still the one of before: it is neither lost nor downloaded again."""
        self.seeding.set_upload_limit(0)
        ready = lambda: self.wanted() and next(iter((self.engine.jobs[self.h].get("archivos") or {}).values()), {}).get("estado") == "listo"
        for case in ("1.5.0", "1.5.0, opened again", "old state", "no state", "not renamed yet"):
            with self.subTest(case=case):
                self.fresh()
                self.want(1)
                self.assertTrue(wait(ready))
                state, resume = (os.path.join(self.where, *x) for x in (("piezas.json",), ("resume", self.h + ".fastresume")))
                self.assertTrue(wait(lambda: os.path.exists(resume)))
                time.sleep(1)
                self.engine._save()
                with open(resume, "rb") as fh:
                    old_resume = fh.read()
                saved, save = [], self.engine._save

                def noted():
                    save()
                    with open(state, encoding="utf-8") as fh:
                        saved.append(json.load(fh))
                with patch.object(self.engine, "_save", noted):
                    if case != "not renamed yet":
                        self.assertTrue(self.engine.rename(self.h, 1, "pack/Author - Title.epub"))
                        self.assertTrue(wait(lambda: os.path.exists(os.path.join(self.books, "pack", "Author - Title.epub")) and self.engine.jobs[self.h]["archivos"]["1"]["nombre"].endswith("Title.epub")))
                    else:
                        with patch.object(self.engine, "handles", {self.h: Mock()}):
                            self.engine.rename(self.h, 1, "pack/Author - Title.epub")
                self.assertEqual(saved[0][self.h]["archivos"]["1"]["nuevo"], "pack/Author - Title.epub")
                self.assertTrue(saved[0][self.h]["archivos"]["1"]["nombre"].endswith(self.names[1]))
                time.sleep(2.5)  # libtorrent writes its state
                self.engine.close()
                a = saved[0][self.h]["archivos"]["1"]
                if "1.5.0" in case:
                    a.pop("nuevo")
                    a["estado"] = "borrado" if "again" in case else "listo"
                elif case == "no state":
                    os.remove(resume)
                elif case == "old state":
                    with open(resume, "wb") as fh:
                        fh.write(old_resume)
                with open(state, "w", encoding="utf-8") as fh:
                    json.dump(saved[0], fh)
                if case != "no state":  # then somebody has to give the list of files again
                    self.seeding.pause()  # nobody to download it from
                self.open(os.path.basename(self.where))
                self.want(1)  # and Download is pressed
                if case == "no state":
                    self.listed()
                self.assertTrue(wait(lambda: self.engine.jobs[self.h]["archivos"]["1"]["estado"] == "listo" and not self.engine.jobs[self.h].get("pedido"), 25),
                                self.engine.jobs[self.h])
                name = self.names[1] if case == "not renamed yet" else "Author - Title.epub"
                self.assertEqual(self.look(), {"notes.txt": self.look()["notes.txt"], name: self.keys[1]})
                self.assertEqual(self.engine.path_of(self.h, self.engine.jobs[self.h]["archivos"]["1"]), os.path.normpath(os.path.join(self.books, "pack", name)))
                self.seeding.resume()

    def test_a_key_that_is_not_an_md5(self):
        """Nothing can be compared with the catalog then: only the note says whose it is."""
        for there in ((1,), ()):
            for whole in (False, True):
                self.fresh(*there)
                self.engine.key_of = lambda name: "aacid__" + os.path.basename(name)[0]
                before = self.look()
                if whole:
                    self.whole()
                else:
                    self.engine.add_files("x/pack.torrent", self.h, self.magnet, ["aacid__1"], [], self.books)
                self.assertTrue(wait(lambda: self.wanted() > (0 if there else 600_000)))
                r = self.engine.remove(self.h) if whole else self.engine.cancel(self.h, "aacid__1")
                if not whole:
                    self.assertEqual((bool(r["stays"]), r["whole"]), (bool(there), None if there else False))
                self.assertEqual(self.settled(), before)

    def test_during_a_check(self):
        """While it checks, libtorrent says that it has nothing."""
        for add in (lambda: self.want(1), self.whole):
            for stop in (lambda: self.engine.remove(self.h), lambda: self.engine.cancel(self.h, self.keys[1])):
                self.fresh(1, 2)
                before = self.look()
                add()
                self.assertGreater(self.wanted(), -1)
                self.engine.handles[self.h].force_recheck()
                stop()
                after = self.settled()
                self.assertEqual({k: after.get(k) for k in before}, before)

    def test_almost_finished(self):
        """At 99 %: the one that was there stays, and the one that the app was making goes."""
        self.fresh(1)
        before = self.look()
        self.want(1, 2)
        self.assertTrue(wait(lambda: self.wanted() > 3_500_000))
        hd = self.engine.handles[self.h]
        while hd.status().total_wanted_done < 0.9 * hd.status().total_wanted and not hd.status().is_finished:
            time.sleep(0.02)
        self.assertIn(self.names[2], self.look())
        left, half = self.engine.remove(self.h)
        self.assertEqual(os.path.normcase(left), os.path.normcase(os.path.join(self.books, "pack")))
        after = self.settled()
        self.assertEqual({k: after.get(k) for k in before}, before)
        self.assertTrue(set(after) - set(before) <= {self.names[2]} and after.get(self.names[2], self.keys[2]) == self.keys[2])

    def test_a_half_file_of_yours_stays_and_it_is_said(self):
        self.fresh()
        self.put(1, self.data[1][:900_000])
        before = self.look()
        self.want(1)
        self.listed()
        self.assertEqual(lastshelf.stop_book(self.keys[1]), {"stays": os.path.normpath(os.path.join(self.books, "pack")), "whole": False})
        self.assertEqual(set(self.settled()), set(before))
        self.want(1)
        self.listed()
        self.assertEqual(self.engine.remove(self.h)[1], os.path.normpath(os.path.join(self.books, "pack")))
        self.assertEqual(set(self.settled()), set(before))

    def test_half_books_of_the_app_go(self):
        for add, stop in ((lambda: self.want(1), lambda: self.engine.cancel(self.h, self.keys[1])),
                          (lambda: self.want(1), lambda: self.engine.remove(self.h)),
                          (self.whole, lambda: self.engine.remove(self.h)), (lambda: self.whole(True), lambda: self.engine.remove(self.h))):
            self.fresh()
            before = self.look()
            add()
            self.assertTrue(wait(lambda: self.wanted() > 600_000 and len(self.look()) > len(before)))
            stop()
            self.assertEqual(self.settled(), before)

    def test_a_donated_torrent_frees_its_space(self):
        self.seeding.set_upload_limit(0)
        self.fresh(3)
        before = self.look()
        self.whole(True)
        self.assertTrue(wait(lambda: self.wanted() and self.engine.handles[self.h].status().is_seeding))
        self.engine.remove(self.h)
        self.assertEqual(self.settled(), before)

    def test_the_notes_outlive_a_restart_and_the_jobs_of_1_5_0_have_none(self):
        for old in (False, True):
            self.fresh(2)
            before = self.look()
            self.want(1, 2)
            self.assertTrue(wait(lambda: self.wanted() > 1_500_000 and self.names[1] in self.look()))
            self.engine.close()
            path = os.path.join(self.where, "piezas.json")
            with open(path, encoding="utf-8") as fh:
                jobs = json.load(fh)
            self.assertEqual([a["propio"] for a in jobs[self.h]["archivos"].values() if not a.get("extra")], [True, False])
            if old:
                jobs[self.h].pop("propio_parts")
                for a in jobs[self.h]["archivos"].values():
                    a.pop("propio")
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(jobs, fh)
            self.open(os.path.basename(self.where))
            self.assertTrue(wait(lambda: self.wanted() and self.h in self.engine.applied and self.engine.handles[self.h].status().state not in mp.CHECKING))
            left, half = self.engine.remove(self.h)
            after = self.settled()
            self.assertEqual({k: after.get(k) for k in before}, before)
            self.assertEqual((self.names[1] in after, bool(half)), (True, True) if old else (False, True))

    def test_files_shared_from_another_folder(self):
        """The torrent is added on top of a folder where the books already are, whichever it is."""
        folder = os.path.join(self.top, "library")
        self.fresh(0, 1, 2, 3, 4, folder=folder)
        before = self.look()
        self.whole()
        self.assertTrue(wait(lambda: self.wanted() and self.engine.handles[self.h].status().is_seeding))
        self.assertEqual(self.engine.remove(self.h), (os.path.join(folder, "pack"), None))
        self.assertEqual(self.settled(), before)

    def test_asked_for_again_at_once(self):
        """What was going to be deleted belongs to the new download."""
        self.want(1)
        self.assertTrue(wait(lambda: self.wanted() > 600_000))
        self.engine.remove(self.h)
        self.want(1)
        self.seeding.set_upload_limit(0)
        self.assertTrue(wait(lambda: self.wanted() and next(iter((self.engine.jobs[self.h].get("archivos") or {}).values()), {}).get("estado") == "listo"))
        self.assertEqual(self.look()[self.names[1]], self.keys[1])

    def test_an_extra_that_was_there_is_not_removed(self):
        a = {"clave": self.keys[1], "nombre": f"pack/{self.names[1]}", "tam": 1, "estado": "listo", "extra": True}
        self.engine.jobs[self.h] = {"ruta": "x/a.torrent", "magnet": "", "libros": {}, "carpeta": self.books, "archivos": {"1": a}}
        for propio, n in ((None, 1), (True, 1), (False, 0)):
            a["propio"] = propio
            self.assertEqual(len(self.engine.extras()), n)
        self.assertIsNone(self.engine.remove_extra(self.h, "1"))

    def test_a_readable_name_never_writes_over_another_file(self):
        self.fresh(1)
        self.put(0, b"another book")
        a = {"nombre": f"pack/{self.names[1]}", "estado": "listo"}
        self.engine.jobs[self.h] = {"ruta": "x/a.torrent", "magnet": "", "libros": {}, "carpeta": self.books, "archivos": {"1": a}}
        hd = self.engine.handles[self.h] = Mock()
        before = self.look()
        self.assertFalse(self.engine.rename(self.h, 1, f"pack/{self.names[0]}"))
        hd.rename_file.assert_not_called()
        a["copia"] = os.path.join(self.books, "pack", self.names[1])
        self.assertFalse(self.engine.rename(self.h, 1, self.names[0]))
        self.assertEqual(self.look(), before)
        self.engine.jobs.clear()
        self.engine.handles.clear()

    def test_a_slow_disk_is_not_another_book(self):
        """The torrent has every piece but the end is not on the disk yet: it waits a minute before saying that it is not the
        one in the catalog, and it does not read the file all the time."""
        for late, ends in ((30, "right"), (999, "different")):
            self.fresh()
            a = {"clave": self.keys[1], "nombre": f"pack/{self.names[1]}", "tam": len(self.data[1]), "estado": "bajando"}
            self.engine.jobs[self.h] = {"ruta": "x/a.torrent", "magnet": "", "libros": {}, "carpeta": self.books, "archivos": {"1": a}}
            self.put(1, self.data[1][:-5000] + bytes(5000))
            begin, reads = time.time(), 0
            for second in range(0, 90, 2):
                if second == late:
                    self.put(1, self.data[1])
                with patch.object(mp.time, "time", return_value=begin + second), patch.object(mp, "md5_of", wraps=mp.md5_of) as read:
                    done = self.engine._verify(self.h, Mock(), a)
                    reads += read.call_count
                if done:
                    break
            self.assertEqual((a["estado"], bool(a.get("distinto"))), ("listo", ends == "different"))
            self.assertLess(reads, 9)
            self.assertGreaterEqual(second, late if ends == "right" else 60)
            self.engine.jobs.clear()


if __name__ == "__main__":
    unittest.main()
