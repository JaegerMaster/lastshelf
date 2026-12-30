"""The copies left in a folder for calibre, which deletes every file it takes from it."""
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

import lastshelf

A, B, C, D = ("%032x" % n for n in range(1, 5))


class CalibreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.books, self.out = os.path.join(tmp.name, "books"), os.path.join(tmp.name, "calibre")
        self.data = os.path.join(tmp.name, "data")
        for folder in (self.books, self.out, self.data):
            os.mkdir(folder)
        self.list = []
        listed = Mock(side_effect=lambda quick=False: (list(self.list), [], 0))
        for name, value in (("DATA", self.data), ("_my_books", listed), ("my_books", listed), ("CALIBRE_MARGIN", 0),
                            ("_CALIBRE", {"error": "", "read": set()})):
            p = patch.object(lastshelf, name, value)
            p.start()
            self.addCleanup(p.stop)
        lastshelf.save_json("config.json", {"carpeta": self.books, "calibre_folder": self.out})

    def book(self, md5, title="A Book", why="quiero", **more):
        path = os.path.join(self.books, md5 + ".epub")
        with open(path, "w") as fh:
            fh.write(md5)
        self.list.append(dict({"id": md5[:8], "clave": md5, "archivo": md5 + ".epub", "ruta": path, "motivo": why, "formato": "epub",
                               "tamano": 32, "progreso": 1, "existe": True, "libro": {"md5": md5, "titulo": title}}, **more))
        return self.list[-1]

    def test_calibre_takes_the_copy_and_the_original_stays(self):
        path = self.book(A)["ruta"]
        self.assertEqual(lastshelf.give_to_calibre(), 1)
        copy = os.path.join(self.out, "A Book.epub")
        self.assertFalse(os.path.samefile(copy, path))
        os.remove(copy)
        self.assertEqual((lastshelf.give_to_calibre(), os.listdir(self.out)), (0, []))
        with open(path) as fh:
            self.assertEqual(fh.read(), A)

    def test_only_finished_books_that_you_chose(self):
        self.book(A, "By a rule", "reglas")
        self.book(B, "Extra", "extra")
        self.book(C, "Donated", "donado")
        self.book(D, "Halfway", progreso=0.5)
        lastshelf.give_to_calibre()
        self.assertEqual(os.listdir(self.out), ["By a rule.epub"])

    def test_two_books_with_the_same_name(self):
        self.book(A)
        self.book(B)
        self.assertEqual(lastshelf.give_to_calibre(), 2)
        self.assertEqual(sorted(os.listdir(self.out)), ["A Book (2).epub", "A Book.epub"])

    def test_a_book_that_gets_its_record_later_is_not_copied_again(self):
        x = self.book(A, clave="10.1000/x", libro=None)
        lastshelf.give_to_calibre()
        x["md5_calc"], x["libro"] = A, {"md5": A, "titulo": "Now with a title"}
        self.assertEqual(lastshelf.give_to_calibre(), 0)

    def test_it_stops_before_filling_the_disk(self):
        self.book(A)
        with patch.object(lastshelf, "CALIBRE_MARGIN", 1 << 60):
            self.assertEqual((lastshelf.give_to_calibre(), lastshelf._CALIBRE["error"]), (0, "space"))
        self.assertEqual((lastshelf.give_to_calibre(), lastshelf._CALIBRE["error"]), (1, ""))

    def test_a_drive_that_is_not_there_is_not_created(self):
        self.book(A)
        os.rmdir(self.out)
        self.assertEqual((lastshelf.give_to_calibre(), lastshelf._CALIBRE["error"], os.path.exists(self.out)), (0, "missing", False))

    def test_a_copy_that_fails_leaves_nothing_behind(self):
        self.book(A)
        with patch("lastshelf_library.os.replace", side_effect=PermissionError):
            self.assertEqual((lastshelf.give_to_calibre(), lastshelf._CALIBRE["error"]), (0, "write"))
        self.assertEqual(os.listdir(self.out), [])
        self.assertEqual(lastshelf.give_to_calibre(), 1)

    def test_a_folder_with_your_books_is_refused(self):
        mine = os.path.join(self.books, "library")
        lastshelf.save_json("carpetas.json", [mine])
        for bad in (self.books, os.path.dirname(self.books), mine, self.data, "calibre"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lastshelf.calibre_folder(bad, lastshelf.config())
        inside = os.path.join(self.books, "for calibre")  # in Docker there may be only one shared folder
        self.assertEqual(lastshelf.calibre_folder(inside, lastshelf.config()), inside)
        self.assertEqual(lastshelf.calibre_folder("  ", lastshelf.config()), "")

    def test_books_found_inside_the_folder_stop_everything(self):
        self.book(A)
        self.book(B, ruta=os.path.join(self.out, "b.epub"))
        self.assertEqual((lastshelf.give_to_calibre(), lastshelf._CALIBRE["error"]), (0, "inside"))

    def test_the_copies_are_not_listed_as_books_of_your_folders(self):
        inside = os.path.join(self.books, "for calibre")
        os.mkdir(inside)
        for folder in (self.books, inside):
            with open(os.path.join(folder, "x.epub"), "w"):
                pass
        found = lastshelf.library.from_folders([self.books], set(), [], skip=inside)
        self.assertEqual([x["ruta"] for x in found], [os.path.join(self.books, "x.epub")])


if __name__ == "__main__":
    unittest.main()
