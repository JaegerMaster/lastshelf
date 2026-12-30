# SPDX-License-Identifier: AGPL-3.0-or-later
"""After an update the new copy starts while the old one still closes. It waits for it, and never ends with nothing open."""
import os
import socket
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler
from unittest.mock import patch

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]

from local_torrent import lastshelf, port  # noqa: E402


class StartTest(unittest.TestCase):
    def setUp(self):
        self.port = port()

    def closing(self, seconds):
        """A copy whose page has stopped but whose engine has not: its port accepts and nobody answers."""
        s = socket.socket()
        s.bind(("127.0.0.1", self.port))
        s.listen(5)
        self.closed = None

        def end():
            self.closed = time.time()
            s.close()
        t = threading.Timer(seconds, end)
        t.start()
        self.addCleanup(t.join)

    def serve(self, handler):
        srv = lastshelf.Server(("127.0.0.1", self.port), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def listen(self, wait=0):
        with patch("builtins.print"):
            srv, number = lastshelf._listen("127.0.0.1", self.port, wait)
        if srv:
            self.addCleanup(srv.server_close)
        return srv, number

    def test_it_waits_for_the_old_copy(self):
        for seconds, wait in ((0.3, 90), (3, 90), (7, 90), (3, 0), (3, 40)):  # 0: you closed the app and opened it again
            with self.subTest(seconds=seconds, wait=wait):
                self.port = port()
                self.closing(seconds)
                srv, number = self.listen(wait)
                self.assertTrue(srv)
                self.assertEqual(number, self.port)
                self.assertTrue(self.closed and time.time() >= self.closed)
                srv.server_close()

    def test_another_program_has_the_port(self):
        class Other(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"<h1>hi</h1>")

            def log_message(self, *a):
                pass

        class Cuts(Other):
            def do_GET(self):
                self.connection.close()
        for handler in (Other, Cuts):
            self.port = port()
            self.serve(handler)
            begin = time.time()
            srv, number = self.listen(90)
            self.assertTrue(srv and number > self.port)
            self.assertLess(time.time() - begin, 15)

    def test_a_port_that_never_answers(self):
        self.closing(20)
        with patch.object(lastshelf, "PATIENCE", 3):
            srv, number = self.listen()
        self.assertTrue(srv and number > self.port)

    def test_a_copy_that_is_open_is_not_opened_twice(self):
        self.serve(lastshelf.Local)
        self.assertEqual(self.listen(), (None, self.port))
        with self.assertRaises(OSError):  # not even by force: on Windows two programs could share a port
            lastshelf.Server(("127.0.0.1", self.port), lastshelf.Local)

    def test_a_port_that_cannot_be_used_says_so(self):
        with patch.object(lastshelf, "Server", side_effect=PermissionError(13, "reserved")), patch.object(lastshelf.time, "sleep"), \
                patch.object(lastshelf, "_already_open", return_value=False), \
                patch.object(lastshelf.time, "time", side_effect=iter(range(10**6))), patch("builtins.print"):
            with self.assertRaises(SystemExit):
                lastshelf._listen("127.0.0.1", self.port, 0)


if __name__ == "__main__":
    unittest.main()
