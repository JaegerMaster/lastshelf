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

    def test_the_page_gets_the_problem(self):
        """The page throws away an answer with "error" in it, so the reason was never shown."""
        self.book(A)
        os.rmdir(self.out)
        lastshelf.give_to_calibre()
        self.assertEqual(lastshelf.calibre_status(), {"folder": self.out, "problem": "missing", "books": 0})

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

    def test_a_folder_that_calibre_would_not_take_or_would_empty_is_refused(self):
        root = os.path.dirname(self.books)
        shelf = os.path.join(root, "Calibre Library")
        os.makedirs(os.path.join(shelf, "Author", "Book"))
        with open(os.path.join(shelf, "metadata.db"), "w"):
            pass
        full = os.path.join(root, "my things")
        os.mkdir(full)
        with open(os.path.join(full, "letter.pdf"), "w"):
            pass
        self.book(A, why="extra")  # an extra counts too: calibre deletes it all the same
        for bad, why in ((shelf, lastshelf.CALIBRE_LIBRARY), (os.path.join(shelf, "Author", "Book"), lastshelf.CALIBRE_LIBRARY),
                         (full, lastshelf.CALIBRE_NOT_EMPTY), (os.path.join(root, "_new"), lastshelf.CALIBRE_NAME),
                         (os.path.join(root, ".new"), lastshelf.CALIBRE_NAME), (self.books, lastshelf.CALIBRE_NO)):
            with self.subTest(bad=bad), self.assertRaises(ValueError) as e:
                lastshelf.check_calibre_folder(bad)
            self.assertEqual(str(e.exception), why)
        lastshelf.check_calibre_folder(self.out)
        lastshelf.check_calibre_folder(os.path.join(root, "not there yet"))
        lastshelf.save_json("calibre_sent.json", {full: {"books": 1, "ids": [A]}})  # copies that calibre did not take yet
        lastshelf.check_calibre_folder(full)

    def test_names_that_calibre_skips_or_that_do_not_fit(self):
        """calibre never takes a file that starts with a dot, and a name of 250 letters has no room for ".partial"."""
        self.book(A, libro=None, archivo="n" * 250 + ".epub")
        self.book(B, libro=None, archivo=".hidden.epub")
        self.assertEqual((lastshelf.give_to_calibre(), lastshelf._CALIBRE["error"]), (2, ""))
        self.assertIn("hidden.epub", os.listdir(self.out))

    @unittest.skipUnless(os.name == "nt", "the limit of 259 letters is from Windows")
    def test_a_deep_folder_gets_shorter_names(self):
        deep = os.path.join(self.out, "d" * 60)
        os.mkdir(deep)
        copies = [lastshelf.library.copy_book(self.book(A)["ruta"], deep, "word " * 38 + ".epub") for _ in range(2)]
        self.assertTrue(all(len(x) + len(".partial") < 260 and os.path.exists(x) for x in copies))
        self.assertEqual(len(set(copies)), 2)

    def test_books_found_inside_the_folder_stop_everything(self):
        self.book(A)
        for why in ("quiero", "extra", "donado"):
            with self.subTest(why=why):
                other = self.book(B, why=why, ruta=os.path.join(self.out, "b.epub"))
                self.assertEqual((lastshelf.give_to_calibre(), lastshelf._CALIBRE["error"]), (0, "inside"))
                self.list.remove(other)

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
