# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every address that the page asks for has somebody who answers it."""
import glob
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import lastshelf  # noqa: E402


class RoutesTest(unittest.TestCase):
    def test_no_address_of_the_page_is_unknown(self):
        with open(os.path.join(ROOT, "lastshelf.py"), encoding="utf-8") as fh:
            code = fh.read()
        code = code[code.index("class Local("):]
        asked = set()
        for path in glob.glob(os.path.join(ROOT, "ui", "*.js")):
            with open(path, encoding="utf-8") as fh:
                asked.update(x.rstrip("/") for x in re.findall(r"[\"'`](/api/[a-z0-9_/-]+)", fh.read()))
        self.assertGreater(len(asked), 30)
        missing = {x for x in asked if not re.search(rf'"{re.escape(lastshelf.inner_route(x))}[/"]', code)
                   and not x.startswith("/api/c/")}  # those of the community go to its server as they are
        self.assertEqual(missing, set())


if __name__ == "__main__":
    unittest.main()
