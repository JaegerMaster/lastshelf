# SPDX-License-Identifier: AGPL-3.0-or-later
"""What downloads now is said at once, also when qBittorrent is on a computer that does not answer."""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402

# the page's own function, with answers that arrive in another order
PAGE = """
let MOTOR_PROPIO = false, METODO = null, ultimaBusqueda = 1; const localStorage = {setItem() {}}, $ = () => ({}), waiting = [];
const traducirPagina = () => {}, pintarInicio = () => {}, pintarQbit = () => {}, api = () => new Promise(ok => waiting.push(ok));
%s
(async () => {
  const a = revisarMetodo(), b = revisarMetodo();
  waiting[1]({activo: "engine"}); await b;
  waiting[0]({activo: "qbittorrent"}); await a;
  console.log(METODO.activo, MOTOR_PROPIO);
})();
"""


class MethodTest(unittest.TestCase):
    def test_it_does_not_wait_for_qbittorrent(self):
        release = threading.Event()
        self.addCleanup(release.set)

        def nobody():
            release.wait(20)
            raise RuntimeError("nobody")
        server = ThreadingHTTPServer(("127.0.0.1", 0), lastshelf.Local)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        up = {"t": 0, "ok": None, "version": "", "error": "", "lock": threading.Lock()}
        with patch.object(lastshelf, "qbit", nobody), patch.object(lastshelf, "_QBIT_UP", up), patch.object(lastshelf, "qbit_used", lambda: True), \
                patch.object(lastshelf, "config", lambda: dict(lastshelf.DEFAULTS, metodo_descarga="engine", carpeta="x")):
            for _ in range(2):  # and while the first one still waits, the second does not either
                start = time.time()
                with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/api/method", timeout=15) as r:
                    self.assertEqual(json.load(r)["activo"], "engine")
                self.assertLess(time.time() - start, 4)

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_a_slow_answer_does_not_undo_a_newer_one(self):
        with open(os.path.join(os.path.dirname(lastshelf.__file__), "ui", "startup.js"), encoding="utf-8") as fh:
            code = fh.read()
        start = code.index("async function revisarMetodo()")
        r = subprocess.run(["node", "-e", PAGE % code[start:code.index("\n}\n", start) + 3]], capture_output=True, encoding="utf-8")
        self.assertEqual(r.stdout.split(), ["engine", "true"], r.stderr)


if __name__ == "__main__":
    unittest.main()
