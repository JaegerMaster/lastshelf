"""The books the website sends to the app, and how the website chooses them."""
import io
import shutil
import subprocess
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

import lastshelf

SITE = Path(__file__).parent.parent / "sitio"
A, B, C = "a" * 32, "b" * 32, "c" * 32


class WantBooksTest(unittest.TestCase):
    def want(self, md5s, lists, titles=None):
        with patch.multiple(lastshelf, ask_server=Mock(return_value={A: {"titulo": "T", "autor": "X"}}),
                            read_json=Mock(return_value=lists), save_json=Mock()), \
                patch.object(lastshelf.threading, "Thread", lambda target, args, daemon: Mock(start=lambda: target(*args))):
            return lastshelf.want_books(md5s, titles)

    def test_they_are_saved_without_waiting_for_the_catalog(self):
        saved = {}
        with patch.multiple(lastshelf, ask_server=Mock(side_effect=RuntimeError("down")), read_json=Mock(return_value={}),
                            save_json=lambda name, lists: saved.update(lists)):
            lastshelf.want_books([A, B], {B: "Named — By"})
        self.assertEqual(saved["quiero"], {A: "", B: "Named — By"})

    def test_extras_marked_no_are_left_out_but_your_book_is_not(self):
        lists = self.want([A, B, C], {"quiero": {C: "mine"}, "no_quiero": {A: "", B: "no"}})
        self.assertEqual(lists, {"quiero": {C: "mine", A: "T — X"}, "no_quiero": {B: "no"}})

    def test_bad_ids_are_refused(self):
        for bad in (None, [], A, ["../x"], [A, 7], [A + "\n"], [A] * 502):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.want(bad, {})


@unittest.skipUnless(shutil.which("node"), "Node is needed to run the website's code")
class WebsiteChoiceTest(unittest.TestCase):
    def node(self, *files, check, before=""):
        code = before + "\n".join((SITE / f).read_text(encoding="utf-8") for f in files)
        subprocess.run(["node", "-"], input='const assert = require("node:assert");\n' + code + check, text=True,
                       encoding="utf-8", check=True)

    def test_extras(self):
        self.node("torrent-file.js", "search/extras.js", before="const addTexts = () => {};", check="""
const id = (c) => c.repeat(32), file = (n, name) => `d6:lengthi${n}e4:pathl${name.length}:${name}ee`;
const info = readBencode(`d5:filesl${file(10, id("a") + ".epub")}${file(5, "cover.jpg")}${file(20, id("B"))}e4:name1:x6:pieces3:\\xffeee`);
assert.deepStrictEqual(booksOf(info), [{ md5: id("a"), bytes: 10 }, { md5: id("b"), bytes: 20 }]);
assert.throws(() => readBencode("d4:name"));
assert.deepStrictEqual([[558560, 5], [2e7, 5], [5e8, 5], [1, 0]].map((x) => extraSpace(...x)), [5e7, 1e8, 1e9, 0]);
const books = (letter, n) => ({ start: 1, books: Array.from({ length: n }, (_, i) => ({ md5: letter + i, bytes: 10 })) });
const from = (xs) => xs.map((x) => x.md5[0]).join("");
assert.strictEqual(from(chooseExtras("o0", books("o", 9), books("r", 9), 60)), "ooorrr");
assert.strictEqual(from(chooseExtras("o0", books("o", 9), books("r", 0), 60)), "oooooo");
assert.strictEqual(from(chooseExtras("o0", books("o", 2), books("r", 9), 60)), "orrrrr");
assert.strictEqual(chooseExtras("o0", books("o", 9999), books("r", 0), 1e9).length, MAX_EXTRAS);
""")

    def test_space_to_give(self):
        self.node("preserve/give.js", before="const BASE = '', location = { hash: '' }, addTexts = () => {}, $ = () => ({ addEventListener() {} }), document = { querySelectorAll: () => [] };", check="""
const cells = [...Array(300).fill([1, 10]), ...Array(300).fill([3, 10]), [9, 1], [0, 1], [1, 0]];
const people = (xs) => [1, 3].map((n) => xs.filter((i) => cells[i][0] === n).length);
assert.deepStrictEqual(people(chooseTorrents(cells, 105, "rarest")), [10, 0]);
assert.deepStrictEqual(people(chooseTorrents(cells, 100, "mixed")), [5, 5]);
assert.deepStrictEqual(people(chooseTorrents(cells, 1e6, "mixed")), [100, 100]);
assert.strictEqual(chooseTorrents(cells, 5, "rarest").length, 0);
assert.deepStrictEqual(chooseTorrents([[1, 10], [1, 10], [2, 10]], 30, "mixed", new Set([1])).sort(), [0, 2]);
""")

    def test_zip(self):
        code = (SITE / "preserve/zip.js").read_text(encoding="utf-8") + """
const files = [["ñ.torrent", "d4:infoe"], ["magnets.txt", "x".repeat(70000)]];
zip(files.map(([name, text]) => ({ name, bytes: new TextEncoder().encode(text) })))
  .arrayBuffer().then((data) => process.stdout.write(Buffer.from(data)));
"""
        data = subprocess.run(["node", "-"], input=code.encode(), capture_output=True, check=True).stdout
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.namelist(), ["ñ.torrent", "magnets.txt"])
            self.assertEqual(z.read("ñ.torrent"), b"d4:infoe")


if __name__ == "__main__":
    unittest.main()
