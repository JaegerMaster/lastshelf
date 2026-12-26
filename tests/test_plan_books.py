import unittest

from lastshelf_plans import collection_of, plan_books

A, B, C = "a" * 32, "b" * 32, "c" * 32


def plan(torrents, siempre, sin_torrent=0):
    return {"torrents": torrents, "reglas": {"siempre": [{"md5": siempre}]},
            "resumen": {"sin_torrent": {"archivos": sin_torrent, "bytes": 1234 if sin_torrent else 0}}}


class PlanBooksTest(unittest.TestCase):
    def test_sources_and_packages(self):
        p = plan([{"btih": "H1", "ruta": "external/libgen_rs_fic/f_1.torrent", "archivos": 1, "bytes": 10, "claves": [A]},
                  {"btih": "H2", "ruta": "managed_by_aa/zlib/pilimi-zlib2-1.torrent", "piezas": True,
                   "libros": [{"md5": B.upper(), "tam": 5}]}], [A, B])
        books = plan_books(p, {A: "", B: ""})
        self.assertEqual(books[A], {"btih": "h1", "ruta": "external/libgen_rs_fic/f_1.torrent",
                                     "coleccion": "Libgen.rs fiction", "estado": "listo", "bytes": 10})
        self.assertEqual((books[B]["estado"], books[B]["bytes"], books[B]["coleccion"]), ("paquete", 5, "Z-Library"))

    def test_missing_book_with_a_file_keyed_by_zlib_id(self):
        # one file of the plan comes with a zlib id instead of an md5: the missing book is still found
        p = plan([{"btih": "H1", "ruta": "x/f_1.torrent", "archivos": 1, "claves": [A]},
                  {"btih": "H2", "ruta": "x/pilimi-zlib-1.torrent", "archivos": 1, "nombres": ["12345"]}], [A, B, C], 1)
        books = plan_books(p, {A: "", B: "", C: ""})
        self.assertNotIn(B, books)  # B or C arrived under the zlib id: unknown which, so neither is marked
        self.assertNotIn(C, books)
        p["torrents"][1]["claves"] = [B]
        self.assertEqual(plan_books(p, {A: "", B: "", C: ""})[C], {"estado": "sin_torrent", "bytes": 1234})

    def test_missing_rule_book_does_not_mark_a_wanted_one(self):
        p = plan([{"btih": "H1", "ruta": "x/f_1.torrent", "archivos": 1, "nombres": ["12345"]}], [A, B], 1)
        self.assertEqual(plan_books(p, {A: ""}), {})  # A came as the zlib id, B (a rule) is the missing one

    def test_collection_names(self):
        self.assertEqual(collection_of("x/annas_archive_data__aacid__upload_files_foo__2024.torrent"), "Community uploads")
        self.assertEqual(collection_of("other/some_thing/x.torrent"), "Some Thing")


if __name__ == "__main__":
    unittest.main()
