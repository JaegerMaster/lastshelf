# SPDX-License-Identifier: AGPL-3.0-or-later
"""The chapters of a book are still well written after we add our style to them."""
import os
import tempfile
import unittest
import zipfile
from xml.etree import ElementTree

from lastshelf_reader import book_part


class ReaderTest(unittest.TestCase):
    def test_a_strict_page_with_and_without_head(self):
        for head in ("<head><title>t</title></head>", ""):
            with self.subTest(head=head), tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, "a.epub")
                with zipfile.ZipFile(path, "w") as z:
                    z.writestr("1.xhtml", f'<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml">{head}<body class="x"><p>text</p></body></html>')
                data, _ = book_part(path, "1.xhtml", 100, True)
                self.assertIn(b"zoom:1.0", data)
                ElementTree.fromstring(data)


if __name__ == "__main__":
    unittest.main()
