# SPDX-License-Identifier: AGPL-3.0-or-later
"""A site with an address that never answers (broken IPv6) must not hold every request."""
import os
import socket
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402

DEAD = (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2001:db8::1", 443, 0, 0))


class FakeSocket:
    """Connects at once to IPv4 and never to IPv6."""
    tried, slow = [], 0

    def __init__(self, family, *_):
        self.family, self.wait = family, None

    def settimeout(self, wait):
        self.wait = wait

    def connect(self, where):
        FakeSocket.tried.append((self.family, self.wait))
        need = 999 if self.family == socket.AF_INET6 else FakeSocket.slow
        if self.wait is not None and need > self.wait:
            time.sleep(self.wait / 100)
            raise socket.timeout("timed out")

    def close(self):
        pass


class ConnectTest(unittest.TestCase):
    def setUp(self):
        FakeSocket.tried, FakeSocket.slow = [], 0
        lastshelf._FAMILY["works"] = None
        self.addCleanup(lastshelf._FAMILY.update, works=None)
        good = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.0.2.1", 443))
        for p in (patch.object(lastshelf.socket, "getaddrinfo", lambda *a, **k: [DEAD, DEAD, good]),
                  patch.object(lastshelf.socket, "socket", FakeSocket)):
            p.start()
            self.addCleanup(p.stop)

    def test_dead_addresses_cost_little_and_only_once(self):
        sock = lastshelf._connect(("x", 443), 120)
        self.assertEqual([w for _, w in FakeSocket.tried], [4, 4, 4])
        self.assertEqual(sock.wait, 120)  # what comes after connecting keeps its own time
        FakeSocket.tried = []
        lastshelf._connect(("x", 443), 120)
        self.assertEqual(FakeSocket.tried, [(socket.AF_INET, 4)])

    def test_a_slow_line_still_connects(self):
        FakeSocket.slow = 9
        self.assertEqual(lastshelf._connect(("x", 443), 20).family, socket.AF_INET)

    def test_nothing_answers(self):
        FakeSocket.slow = 999
        with self.assertRaises(socket.timeout):
            lastshelf._connect(("x", 443), 20)


if __name__ == "__main__":
    unittest.main()
