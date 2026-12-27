# SPDX-License-Identifier: AGPL-3.0-or-later
"""See what can be shared: asks for several torrents at once, tries again, and says which ones did not answer."""
import hashlib
import os
import sys
import shutil
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402

try:
    import libtorrent as lt
except ImportError:
    lt = None

SIZE = 64 * 1024


def torrent(md5):
    info = lt.bencode({b"name": f"{md5}.epub".encode(), b"length": SIZE, b"piece length": 16384, b"pieces": bytes(20 * 4)})
    return hashlib.sha1(info).hexdigest(), info


@unittest.skipUnless(lt, "needs libtorrent")
class ShareScanTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)  # a request on its way can still write there
        self.books, self.info, self.torrents, self.asked, self.slow, self.fails = {}, {}, {}, [], 0, {}
        for i in range(12):
            md5 = f"{i:032x}"
            self.books[md5] = os.path.join(folder, md5)
            with open(self.books[md5], "wb") as fh:
                fh.write(bytes(SIZE))
            h, info = torrent(md5)
            self.info[h] = info
            self.torrents[h] = {"claves": [md5], "nombres": [], "ruta": f"x/{i}.torrent", "magnet": "m", "seeders": i}
        self.saved, lock = {}, threading.Lock()

        def server(path, body=None, **_):
            if path == "/api/piece-sizes":
                return dict.fromkeys(body["torrents"], 16384)
            h = path[-40:]
            with lock:
                self.asked.append(h)
                left = self.fails.get(h, 0)
                self.fails[h] = left - 1
            time.sleep(self.slow)
            if left > 0:
                raise lastshelf.NoAnswer("no answer")
            return self.info[h]
        for name, value in {"data_path": lambda n: os.path.join(folder, n), "read_json": lambda n, d: ["x"], "mine": lambda: None,
                            "save_json": lambda n, v: self.saved.update({n: v}), "ask_server": server,
                            "_my_loose_books": lambda t: (self.books, 12, 0), "_my_torrents": lambda t, b: self.torrents,
                            "TASK": SimpleNamespace(stop=Mock(wait=Mock(return_value=False)))}.items():
            change = patch.object(lastshelf, name, value)
            change.start()
            self.addCleanup(change.stop)

    def scan(self):
        t = SimpleNamespace(stop=threading.Event(), data=None)
        lastshelf.task_scan_mine(t)
        return t.data["mine"], self.saved["share_scan.json"]["torrents"]

    def test_asks_for_several_at_once_and_keeps_the_order(self):
        self.slow = 0.25
        start = time.monotonic()
        summary, chosen = self.scan()
        self.assertLess(time.monotonic() - start, 2)  # one by one it would be 3 seconds
        self.assertEqual([x["btih"] for x in chosen], list(self.torrents))  # the rarest first
        self.assertEqual((summary["can"], summary["silent"], len(self.asked)), (12, 0, 12))

    def test_tries_again_and_counts_the_ones_that_never_answer(self):
        one, two = list(self.torrents)[3:5]
        self.fails = {one: 2, two: 99}
        summary, chosen = self.scan()
        self.assertEqual((summary["can"], summary["silent"]), (11, 1))
        self.asked.clear()
        self.fails = {}
        self.assertEqual(self.scan()[0]["can"], 12)
        self.assertEqual(self.asked, [two])  # the others were kept

    def test_without_connection_it_says_so(self):
        self.fails = dict.fromkeys(self.torrents, 99)
        with patch.object(lastshelf, "_ahead", lambda work, items: (x for x in [lastshelf.NoAnswer("no answer")] * 30)):
            self.torrents.update({f"{i:040x}": dict(next(iter(self.torrents.values()))) for i in range(30)})
            with self.assertRaises(lastshelf.NoAnswer):
                self.scan()

    def test_only_as_many_as_there_is_room_for(self):
        import share_mine
        with patch.object(share_mine, "MAX_TORRENTS", 5):
            summary, chosen = self.scan()
        self.assertEqual((len(chosen), summary["left_out"]), (5, 7))
        self.assertLessEqual(len(self.asked), 9)  # a few on their way, not all


if __name__ == "__main__":
    unittest.main()
