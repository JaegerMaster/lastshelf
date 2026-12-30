# SPDX-License-Identifier: AGPL-3.0-or-later
"""Big books, books that are a trap and pages full of covers do not take much memory."""
import hashlib
import http.client
import os
import shutil
import struct
import sys
import tempfile
import threading
import time
import tracemalloc
import unittest
import zipfile
import zlib
from http.server import ThreadingHTTPServer
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402
import motor_piezas  # noqa: E402

MB = 1024 ** 2
ID = "a" * 40


def peak(work):
    """(what it returns, the most MB that Python held at once while it ran)"""
    tracemalloc.start()
    try:
        result = work()
        return result, tracemalloc.get_traced_memory()[1] / MB
    finally:
        tracemalloc.stop()


class FolderTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)

    def path(self, name):
        return os.path.join(self.folder, name)


class BooksTest(FolderTest):
    def setUp(self):
        super().setUp()
        for name, value in {"_FILE_META": {"datos": {}, "cambios": 0, "t": 0}, "save_json": Mock()}.items():
            change = patch.object(lastshelf, name, value)
            change.start()
            self.addCleanup(change.stop)

    def trap(self):
        """An EPUB of a few KB whose description takes 100 MB when it is opened."""
        path = self.path("trap.epub")
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("META-INF/container.xml", '<rootfile full-path="c.opf"/>')
            with z.open("c.opf", "w") as fh:
                fh.write(b"<dc:title>A title</dc:title>")
                for _ in range(100):
                    fh.write(bytes(MB))
        return path

    def test_reading_the_title_does_not_open_all_of_it(self):
        meta, most = peak(lambda: lastshelf.file_meta(self.trap()))
        self.assertEqual(meta["titulo"], "A title")
        self.assertLess(most, 20)

    def test_looking_for_the_cover_does_not_open_all_of_it(self):
        path = self.trap()
        self.assertLess(peak(lambda: lastshelf.cover_in_file(path))[1], 20)

    def test_the_reader_refuses_a_part_that_is_too_big(self):
        path = self.trap()
        with patch.object(lastshelf.reader, "MAX_PART", 5 * MB):
            def read():
                with self.assertRaises(ValueError):
                    lastshelf.reader.book_part(path, "c.opf")
                with self.assertRaises(ValueError):
                    lastshelf.reader.reader_info(path)
            self.assertLess(peak(read)[1], 20)

    def test_covers_are_not_kept_for_ever(self):
        def comic(i):
            path = self.path(f"{i}.cbz")
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("01.jpg", b"\xff\xd8\xff" + bytes([i]) * MB)
            return path
        comics = [comic(i) for i in range(12)]
        with patch.object(lastshelf, "_COVERS", lastshelf.Covers(3 * MB) if hasattr(lastshelf, "Covers") else {}):
            tracemalloc.start()
            self.addCleanup(tracemalloc.stop)
            for path in comics:
                self.assertEqual(lastshelf.cover_in_file(path)[1], "image/jpeg")
            self.assertLess(tracemalloc.get_traced_memory()[0] / MB, 5)
            with patch.object(lastshelf.zipfile, "ZipFile", Mock(side_effect=AssertionError("opened again"))):
                self.assertEqual(lastshelf.cover_in_file(comics[-1])[0][3], 11)  # the last ones are still at hand

    def test_the_list_is_made_once_at_a_time(self):
        now, most, made, lock = [0], [0], [0], threading.Lock()

        def books(quick=False):
            with lock:
                now[0], made[0] = now[0] + 1, made[0] + 1
                most[0] = max(most[0], now[0])
            time.sleep(0.2)
            with lock:
                now[0] -= 1
            return [], [f"list {made[0]}"], 0
        answers = []
        with patch.object(lastshelf, "_my_books", books), patch.object(lastshelf, "read_json", return_value=[]), \
                patch.dict(lastshelf._LIST):
            threads = [threading.Thread(target=lambda: answers.append(lastshelf.book_list(True))) for _ in range(8)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(most[0], 1)
            self.assertLessEqual(made[0], 3)  # the ones that waited share a list made after they asked
            self.assertEqual(len(answers), 8)
            before = made[0]
            self.assertIn(f"list {before + 1}".encode(), lastshelf.book_list(True))  # a new request, a new list

    def test_a_slow_catalog_does_not_pile_up_covers(self):
        answer, waiting = threading.Event(), []

        def upload(md5):
            waiting.append(md5)
            answer.wait(20)
        self.addCleanup(answer.set)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), lastshelf.Local)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        ids = [f"{i:032x}" for i in range(30)]
        with patch.object(lastshelf, "server_cover", return_value=None), patch.object(lastshelf, "upload_cover", upload), \
                patch.dict(lastshelf._MY, con_tapa=dict.fromkeys(ids, "x")), patch.dict(lastshelf.ACCESS, clave=""):
            web = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=20)
            for i in ids:
                web.request("GET", "/api/cover/" + i)
                r = web.getresponse()
                r.read()
                self.assertEqual(r.status, 404)
            web.close()
        self.assertTrue(0 < len(waiting) <= 4, len(waiting))

    def test_a_big_pdf_is_sent_as_it_is_read(self):
        path, block = self.path("scan.pdf"), os.urandom(MB)
        with open(path, "wb") as fh:
            fh.write(b"%PDF-1.4\n")
            for _ in range(60):
                fh.write(block)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), lastshelf.Local)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def read():
            m = hashlib.md5()
            web = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=20)
            web.request("GET", "/file/x")
            r = web.getresponse()
            for chunk in iter(lambda: r.read(MB), b""):
                m.update(chunk)
            web.close()
            return m.hexdigest(), r.getheader("Content-Type"), int(r.getheader("Content-Length"))
        with patch.object(lastshelf, "path_of_id", return_value=path), patch.dict(lastshelf.ACCESS, clave=""):
            result, most = peak(read)
        self.assertEqual(result, (lastshelf.file_md5(path), "application/pdf", os.path.getsize(path)))
        self.assertLess(most, 20)


@unittest.skipUnless(motor_piezas.available(), "needs libtorrent")
class PackageTest(FolderTest):
    def setUp(self):
        super().setUp()
        with patch.object(motor_piezas.lt, "session", Mock()), patch.object(motor_piezas.Engine, "_loop", Mock()):
            self.engine = motor_piezas.Engine(self.path("data"), self.path("books"), log=Mock())

    def package(self, content, **book):
        """A torrent made of two files, with the package cut between them. Returns the book, to take it out."""
        base = os.path.join(self.engine.packages_dir, ID)
        os.makedirs(base, exist_ok=True)
        cut = len(content) // 3
        for name, part in (("1", content[:cut]), ("2", content[cut:])):
            with open(os.path.join(base, name), "wb") as fh:
                fh.write(part)
        files = Mock(num_files=lambda: 2, file_offset=lambda i: (0, cut)[i], file_path=lambda i: "12"[i],
                     file_size=lambda i: (cut, len(content) - cut)[i])
        self.engine.jobs[ID] = {"ruta": "x", "magnet": "", "libros": {}}
        self.engine.handles[ID] = Mock()
        self.engine.handles[ID].torrent_file.return_value.files.return_value = files
        return {"_s": 0, "_e": len(content), "extension": "pdf", **book}

    def take_out(self, content, **book):
        return self.engine._extract(ID, self.package(content, **book))

    def left(self):
        return os.listdir(self.engine.folder) if os.path.isdir(self.engine.folder) else []

    def assertBook(self, path, content):
        with open(path, "rb") as fh:
            self.assertEqual(hashlib.md5(fh.read()).hexdigest(), hashlib.md5(content).hexdigest())

    @staticmethod
    def zipped(body, method, extra=b"xyz"):
        return struct.pack("<4sHHHHHIIIHH", b"PK\3\4", 20, 0, method, 0, 0, 0, 0, 0, 4, len(extra)) + b"name" + extra + body

    @staticmethod
    def tar(content, size=None):
        head = bytearray(512)
        head[124:136] = b"%011o\0" % (len(content) if size is None else size)
        return bytes(head) + content

    def test_a_big_book_goes_through_memory_bit_by_bit(self):
        book = os.urandom(MB) * 60
        md5 = hashlib.md5(book).hexdigest()
        package = self.package(self.tar(book), md5=md5, inicio=512)
        for _ in range(2):  # the second time it is already in your folder, and it is compared with it
            path, most = peak(lambda: self.engine._extract(ID, dict(package)))
            self.assertLess(most, 10)
        self.assertBook(path, book)
        self.assertEqual(self.left(), [md5 + ".pdf"])

    def test_every_kind_of_package(self):
        book = os.urandom(3000) * 900
        z = zlib.compressobj(6, zlib.DEFLATED, -15)
        packed = z.compress(book) + z.flush()
        for name, content, more in (("tar", self.tar(book) + b"padding", {"inicio": 512}),
                                    ("tar without a size", self.tar(book, 0), {"inicio": 512}),
                                    ("start of a file", book, {"inicio": 0}),
                                    ("stored", self.zipped(book, 0), {"tipo": "zip"}),
                                    ("deflated", self.zipped(packed, 8) + b"next file", {"tipo": "zip"})):
            with self.subTest(name):
                shutil.rmtree(self.engine.folder, True)
                self.assertBook(self.take_out(content, md5=hashlib.md5(book).hexdigest(), **more), book)

    def test_a_wrong_book_leaves_nothing_behind(self):
        for content, more in ((self.tar(b"other"), {"inicio": 512}), (b"not a zip" * 9, {"tipo": "zip"}),
                              (self.zipped(b"x", 99), {"tipo": "zip"})):
            with self.assertRaises(ValueError):
                self.take_out(content, md5="b" * 32, **more)
            self.assertEqual(self.left(), [])

    def test_a_file_that_grows_too_much_is_left_before_it_fills_anything(self):
        z = zlib.compressobj(9, zlib.DEFLATED, -15)
        packed = b"".join(z.compress(bytes(MB)) for _ in range(300)) + z.flush()
        package = self.package(self.zipped(packed, 8), md5="b" * 32, tipo="zip")

        def take():
            with self.assertRaises(ValueError):
                self.engine._extract(ID, package)
        self.assertLess(peak(take)[1], 10)
        self.assertEqual(self.left(), [])


if __name__ == "__main__":
    unittest.main()
