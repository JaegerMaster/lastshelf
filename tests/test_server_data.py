"""What the catalog server says never decides where a file is written, and it only hears about our own torrents."""
import contextlib
import hashlib
import json
import os
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import lastshelf
import lastshelf_nucleo as core

ID = "ab" * 20
MAGNET = "magnet:?xt=urn:btih:" + ID
BAD = ["", None, 7, "..", "../../x", "..\\..\\x", "C:\\x", "/x", ID + "/..", ID[:-1], ID + "\n", "z" * 40]


class ServerDataTest(unittest.TestCase):
    def test_torrent_id(self):
        self.assertEqual(core.torrent_id(ID.upper(), MAGNET + "&dn=book"), ID)
        for bad in BAD:
            self.assertEqual(core.torrent_id(bad), "", bad)
        for magnet in ("", 7, "magnet:?xt=urn:btih:" + "cd" * 20, MAGNET + "ab"):
            self.assertEqual(core.torrent_id(ID, magnet), "", magnet)

    def test_file_ext(self):
        for good in ("pdf", "EPUB", ".djvu", "cbz", "7z", "azw3"):
            self.assertEqual(core.file_ext(good), good.lower().lstrip("."))
        for bad in ("exe", "BAT", "lnk", "", None, "a/b", "..\\x", "pdf/../../x.bat", "pdf\n.bat", "x" * 30):
            self.assertEqual(core.file_ext(bad), "bin", bad)
        self.assertEqual(lastshelf.nombre_legible({"titulo": "A Book", "autor": "Someone"}, "/../x.bat"), "Someone - A Book.bin")

    def test_engine_stays_in_its_folder(self):
        import motor_piezas
        if not motor_piezas.disponible():
            self.skipTest("libtorrent is not installed")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            data = os.path.join(folder, "pieces")
            os.makedirs(data)
            with open(os.path.join(data, "piezas.json"), "w") as fh:  # saved by an older version
                json.dump({"../../old": {"ruta": "old", "magnet": MAGNET, "libros": []}}, fh)
            engine = motor_piezas.Motor(data, os.path.join(folder, "books"), 6955, escribir=Mock())
            try:
                self.assertEqual(engine.trabajos, {})
                for bad in BAD:
                    with self.assertRaises(RuntimeError):
                        engine.agregar({"ruta": "x", "btih": bad, "magnet": MAGNET, "libros": []})
                    with self.assertRaises(RuntimeError):
                        engine.donar_rango("x", bad, MAGNET, 0, 0, 10)
                    with self.assertRaises(RuntimeError):
                        engine.agregar_completo("x", bad, MAGNET, folder)
                self.assertEqual(engine.trabajos, {})
                engine.donar_rango("x", ID.upper(), MAGNET, 0, 0, 10)
                self.assertEqual(list(engine.trabajos), [ID])
            finally:
                engine.cerrar()

    def test_torrent_data_is_checked_before_it_is_saved(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(lastshelf, "ruta", lambda n: os.path.join(folder, n)):
            with patch.object(lastshelf, "remoto", Mock(return_value=b"data")) as server:
                self.assertIsNone(lastshelf._torrent_info("../../x"))
                server.assert_not_called()
                self.assertIsNone(lastshelf._torrent_info(ID))
                self.assertEqual(os.listdir(folder), [])
                h = hashlib.sha1(b"data").hexdigest()
                self.assertEqual(lastshelf._torrent_info(h), b"data")
                self.assertEqual(os.listdir(os.path.join(folder, "mine_scan")), [h + ".info"])

    def test_donate_only_sends_our_torrents(self):
        ours, donated, private = "1" * 40, "2" * 40, "3" * 40
        offered = [{"ruta": "a/x.torrent", "btih": h, "magnet": "magnet:?xt=urn:btih:" + h, "bytes": 5, "seeders": 1}
                   for h in (private, "4" * 40)] + [{"ruta": "bad", "btih": "../x", "magnet": MAGNET, "bytes": 5, "seeders": 1}]
        qb, task = Mock(), SimpleNamespace(escribir=Mock(), parar=threading.Event(), datos=None)
        qb.get.side_effect = lambda path: json.dumps([] if "category=" in path else [
            {"hash": ours, "category": "lastshelf"}, {"hash": donated, "category": "lastshelf-donated"},
            {"hash": private.upper(), "category": "holidays"}, {"hash": "5" * 40, "category": ""}])
        settings = {"categoria": "", "carpeta": "", "piezas": False}
        with contextlib.ExitStack() as fakes:
            for name, value in {"config": lambda: settings, "metodo": lambda *a: "qbittorrent", "qbit_para_leer": lambda: qb,
                                "_guardados": dict, "leer_json": lambda n, d: d, "guardar_json": Mock(), "marcar_qbit_usado": Mock(),
                                "remoto": Mock(return_value={"torrents": offered, "bytes": 15})}.items():
                fakes.enter_context(patch.object(lastshelf, name, value))
            fakes.enter_context(patch.dict(lastshelf._MOTOR, {"m": None}))
            lastshelf.tarea_donar(task, 1)
            path, body = lastshelf.remoto.call_args.args
        self.assertEqual((path, body["tengo"]), ("/api/donate", [ours, donated]))
        self.assertEqual([c.args[1]["urls"][-40:] for c in qb.post.call_args_list], ["4" * 40])  # not the one you had
        self.assertEqual(task.datos["bytes"], 5)


if __name__ == "__main__":
    unittest.main()
