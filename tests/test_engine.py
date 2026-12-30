# SPDX-License-Identifier: AGPL-3.0-or-later
"""The download engine, without network: saving, books that the disk has not written yet, and deleted books."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import motor_piezas  # noqa: E402

ID, MD5 = "a" * 40, "b" * 32


@unittest.skipUnless(motor_piezas.available(), "needs libtorrent")
class EngineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name
        with patch.object(motor_piezas.lt, "session", Mock()), patch.object(motor_piezas.Engine, "_loop", Mock()):
            self.engine = motor_piezas.Engine(os.path.join(tmp.name, "data"), os.path.join(tmp.name, "books"), log=Mock(),
                                              key_of=lambda name: os.path.basename(name).split(".")[0])

    def package(self):
        book = {"md5": MD5, "estado": "bajando", "_p": [0]}
        self.engine.jobs[ID] = {"ruta": "x/a.torrent", "magnet": "", "libros": {MD5: book}}
        self.engine.handles[ID] = Mock()
        self.engine.applied.add(ID)
        self.engine._handle_fault = Mock(return_value=False)
        return book

    def after(self, seconds):
        with patch.object(motor_piezas.time, "time", return_value=time.time() + seconds):
            self.engine._check()

    def test_waits_for_the_disk_before_calling_a_book_broken(self):
        book = self.package()
        self.engine._extract = Mock(side_effect=ValueError("the md5 does not match"))
        for _ in range(5):  # the engine can go round many times in a second
            self.engine._check()
        self.assertEqual((book["estado"], self.engine._extract.call_count), ("bajando", 1))
        self.engine._extract = Mock(return_value="book.epub")
        self.after(3)
        self.assertEqual(book["estado"], "listo")

    def test_a_book_that_is_really_broken_ends_in_error(self):
        book = self.package()
        self.engine._extract = Mock(side_effect=ValueError("the md5 does not match"))
        for seconds in (0, 3, 10, 20, 40, 80, 120):
            self.after(seconds)
        self.assertEqual((book["estado"], book["error"], book["intentos"]), ("error", "the md5 does not match", 6))

    def test_two_threads_can_save_at_once(self):
        errors = []

        def save():
            try:
                for _ in range(40):
                    self.engine._save()
            except OSError as e:
                errors.append(e)
        self.engine.jobs[ID] = {"ruta": "x", "magnet": "m" * 200000, "libros": {}}
        threads = [threading.Thread(target=save) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        with open(self.engine._state_path(), encoding="utf-8") as fh:
            self.assertEqual(list(json.load(fh)), [ID])

    def ask_again(self, folder):
        file = {"clave": MD5, "nombre": f"t/{MD5}.epub", "tam": 5, "estado": "listo"}
        self.engine.jobs[ID] = {"ruta": "x/a.torrent", "magnet": "", "libros": {}, "carpeta": folder, "destino": folder,
                                "archivos": {"0": file}, "pedido": {"claves": [MD5], "nombres": []}}
        self.assertTrue(self.engine._resolve(ID, [(0, 5, f"t/{MD5}.epub")]))
        return file["estado"], ID in self.engine.recheck

    def test_a_deleted_book_is_downloaded_again_when_asked_for(self):
        self.assertEqual(self.ask_again(self.folder), ("bajando", True))

    def test_a_book_on_a_disconnected_drive_is_not_taken_as_deleted(self):
        self.assertEqual(self.ask_again(os.path.join(self.folder, "drive that is not there")), ("listo", False))

    def ask_for_extras(self, answers):
        """The engine looks at a torrent that keeps getting pieces: how many times the server is asked."""
        self.package()["estado"] = "listo"
        have, info = [], Mock(piece_length=lambda: 10, num_pieces=lambda: 1000, total_size=lambda: 10000)
        self.engine.have = lambda hd: [i < len(have) for i in range(1000)]
        self.engine._check_files = Mock()
        handle = self.engine.handles[ID]
        handle.torrent_file.return_value = info
        handle.status.side_effect = lambda: Mock(has_metadata=True, num_pieces=len(have))
        self.engine.neighbors = Mock(side_effect=answers)

        def after(seconds):
            have.append(1)
            self.after(seconds)
            return self.engine.neighbors.call_count
        return after

    def test_a_download_does_not_ask_for_extras_with_every_piece(self):
        after = self.ask_for_extras([[], []])
        self.assertEqual([after(s) for s in (0, 2, 60, 130, 140)], [1, 1, 1, 2, 2])

    def test_a_busy_server_is_asked_less_and_less(self):
        after = self.ask_for_extras(RuntimeError("busy"))
        self.assertEqual([after(s) for s in (0, 5, 125, 250, 370, 380)], [1, 1, 2, 2, 3, 3])
        self.assertIn(ID, self.engine.jobs)


if __name__ == "__main__":
    unittest.main()
