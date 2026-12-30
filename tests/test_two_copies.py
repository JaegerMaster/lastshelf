# SPDX-License-Identifier: AGPL-3.0-or-later
"""Only one copy of the app for each data folder, whatever port it got. With real processes, only in 127.0.0.1."""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), ROOT]

from local_torrent import lastshelf, port, wait  # noqa: E402

COPY = """import sys, time
sys.path.insert(0, sys.argv[1])
import lastshelf as L
L.method, L.mine = lambda *a, **k: "engine", lambda *a, **k: None
class Engine:
    jobs = {}
    def close(self): time.sleep(float(sys.argv[3]))
L._ENGINE["m"] = Engine()
if len(sys.argv) > 4: L.threading.Timer(float(sys.argv[4]), L.quit_app).start()
L.run(int(sys.argv[2]), False)
print("ENDED", flush=True)
"""


class Other(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *a):
        pass


class TwoCopiesTest(unittest.TestCase):
    def setUp(self):
        self.top = tempfile.mkdtemp(prefix="copies_")
        self.addCleanup(shutil.rmtree, self.top, True)
        self.port = port()

    def start(self, data, number=None, closes=0, stay=None):
        out = open(os.path.join(self.top, f"{time.time_ns()}.txt"), "w+", encoding="utf-8")
        p = subprocess.Popen([sys.executable, "-u", "-c", COPY, ROOT, str(number or self.port), str(closes), *([str(stay)] if stay else [])],
                             env=dict(os.environ, LASTSHELF_DATA=os.path.join(self.top, data), PYTHONIOENCODING="utf-8"), stdout=out, stderr=out)

        def end():
            p.kill()
            p.wait()
            out.close()
        self.addCleanup(end)

        def said():
            with open(out.name, encoding="utf-8") as fh:
                return fh.read()
        p.said = said
        return p

    def opened(self, p, number):
        self.assertTrue(wait(lambda: "Abierto en" in p.said() or p.poll() is not None), p.said())
        self.assertIn(f"Abierto en http://127.0.0.1:{number}/", p.said())
        self.assertTrue(wait(lambda: lastshelf._who_answers(number) == "locked", 15))

    def test_the_same_folder_through_another_port(self):
        """Another program had the port when the first copy started, and it has gone when the second one does."""
        srv = ThreadingHTTPServer(("127.0.0.1", self.port), Other)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        first = self.start("one")
        self.opened(first, self.port + 1)
        srv.shutdown()
        srv.server_close()
        second = self.start("one")
        self.assertEqual(second.wait(30), 0)
        self.assertIn(f"already open at http://127.0.0.1:{self.port + 1}/", second.said())
        self.assertIsNone(first.poll())
        first.kill()  # and killed, it leaves nothing locked
        first.wait()
        self.opened(self.start("one"), self.port)

    def test_two_folders_at_once(self):
        first = self.start("one")
        self.opened(first, self.port)
        second = self.start("two")
        self.opened(second, self.port + 1)
        self.assertIsNone(first.poll())

    def test_the_one_that_closes_is_waited_for(self):
        """Also when the new one asks for another port."""
        first = self.start("one", closes=4, stay=3)
        self.opened(first, self.port)
        self.assertTrue(wait(lambda: lastshelf._who_answers(self.port) != "locked"))
        second = self.start("one", self.port + 5)
        self.assertTrue(wait(lambda: "Abierto en" in second.said()), second.said())
        self.assertIn("ENDED", first.said())
        self.opened(second, self.port + 5)

    def test_a_folder_without_locks(self):
        with patch.object(lastshelf, "DATA", self.top), patch.dict(lastshelf.PROCESS, lock=None):
            name = "msvcrt.locking" if os.name == "nt" else "fcntl.flock"
            with patch(name, side_effect=OSError(22, "not supported")):
                self.assertEqual(lastshelf._lock_data(), "none")
                self.assertIsNone(lastshelf._take_data(0))
            self.assertIsNone(lastshelf.PROCESS["lock"])
            with patch("builtins.open", side_effect=PermissionError(13, "read only")):
                self.assertEqual(lastshelf._lock_data(), "none")
            self.assertEqual(lastshelf._lock_data(), "mine")
            mine = lastshelf.PROCESS["lock"]
            self.assertEqual(lastshelf._lock_data(), "taken")
            with patch.object(lastshelf, "CLOSING", 1), patch("builtins.print"), self.assertRaises(SystemExit):
                lastshelf._take_data(0)  # it does not answer: it says so, and does not open a second one
            mine.close()


if __name__ == "__main__":
    unittest.main()
