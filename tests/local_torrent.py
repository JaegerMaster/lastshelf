# SPDX-License-Identifier: AGPL-3.0-or-later
"""A real torrent for the tests, that never leaves this computer: made-up files, 127.0.0.1 and no DHT."""
import hashlib
import os
import shutil
import socket
import sys
import tempfile
import time
import unittest
import warnings
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402
import motor_piezas as mp  # noqa: E402

LOCAL = {"enable_dht": False, "enable_lsd": False, "enable_upnp": False, "enable_natpmp": False, "allow_multiple_connections_per_ip": True}


def port():
    """Free for TCP and for UDP: Windows can have only one of them reserved, and then libtorrent does not listen at all."""
    while True:
        with socket.socket() as s, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            s.bind(("127.0.0.1", 0))
            try:
                u.bind(s.getsockname())
            except OSError:
                continue
            return s.getsockname()[1]


def wait(what, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(0.2)
    return False


class Base(unittest.TestCase):
    def setUp(self):
        warnings.simplefilter("ignore", DeprecationWarning)
        self.top = tempfile.mkdtemp(prefix="extras_")
        self.addCleanup(shutil.rmtree, self.top, True)
        self.books = os.path.join(self.top, "books")
        for name, value in {"DATA": self.top, "_ENGINE": dict(lastshelf._ENGINE, m=None), "_MINE": dict(lastshelf._MINE, m=None),
                            "_MY": dict(lastshelf._MY, meta={}), "_load_records": Mock()}.items():
            change = patch.object(lastshelf, name, value)
            change.start()
            self.addCleanup(change.stop)

    def remove(self):
        task = lastshelf.Task()
        lastshelf.task_remove_extras(task)
        return task.data


@unittest.skipUnless(mp.available(), "needs libtorrent")
class LocalTorrent(Base):
    def setUp(self):
        super().setUp()
        lt = mp.lt
        self.real = lt.session
        source = os.path.join(self.top, "source", "pack")
        os.makedirs(source)
        for i in range(60):
            data = os.urandom(9000 + i * 700)
            with open(os.path.join(source, hashlib.md5(data).hexdigest()), "wb") as fh:
                fh.write(data)
        self.names = sorted(os.listdir(source))
        fs = lt.file_storage()
        lt.add_files(fs, source)
        made = lt.create_torrent(fs, 256 * 1024, lt.create_torrent.v1_only)
        lt.set_piece_hashes(made, os.path.dirname(source))
        self.info = lt.torrent_info(made.generate())
        self.h, self.chosen = str(self.info.info_hash()), self.names[30]
        p, self.seed_port = lt.add_torrent_params(), port()
        p.ti, p.save_path = self.info, os.path.dirname(source)
        self.seed = self.session(self.seed_port)
        ready = self.seed.add_torrent(p)
        self.assertTrue(wait(lambda: ready.status().is_seeding))
        self.engine = None
        self.addCleanup(lambda: self.engine.close())
        self.open()
        self.magnet = f"magnet:?xt=urn:btih:{self.h}&x.pe=127.0.0.1:{self.seed_port}"
        self.engine.add_files("x/pack.torrent", self.h, self.magnet, [self.chosen], [], self.books)
        hd = self.engine.handles[self.h]

        def call():
            if not hd.status().num_peers:  # if the first call fails, libtorrent takes a minute to call again
                hd.connect_peer(("127.0.0.1", self.seed_port))
            return True
        self.assertTrue(wait(lambda: call() and len(self.files()) > 3 and all(a["estado"] == "listo" for a in self.files().values())),
                        (self.files(), self.engine.handles[self.h].status().num_peers, self.engine.log.mock_calls))
        self.assertTrue(wait(lambda: os.path.exists(os.path.join(self.books, f".{self.h}.parts"))))

    def session(self, number, more=None):
        return self.real({**(more or {}), **LOCAL, "listen_interfaces": f"127.0.0.1:{number}"})

    def open(self):
        self.port = port()
        with patch.object(mp.lt, "session", lambda s: self.session(self.port, s)):
            self.engine = mp.Engine(os.path.join(self.top, "data"), self.books, key_of=os.path.basename, want_extra=lambda k: True, log=Mock())
        lastshelf._ENGINE["m"] = self.engine

    def files(self):
        return self.engine.jobs[self.h].get("archivos") or {}

    def on_disk(self):
        return {f for _, _, fs in os.walk(self.books) for f in fs if not f.endswith(".parts")}

    def ready_to_remove(self):
        """libtorrent takes a moment to write down where each piece is."""
        self.assertTrue(wait(lambda: all(self.engine._in_parts(self.h, int(x["id"]), x["ruta"]) for x in self.engine.extras())))

    def somebody_gets_it(self):
        """Another person, that only knows us, downloads the chosen book."""
        other, p = self.session(port()), mp.lt.add_torrent_params()
        p.ti, p.save_path = self.info, tempfile.mkdtemp(dir=self.top)
        fs = self.info.files()
        p.file_priorities = [4 if self.chosen in fs.file_path(i) else 0 for i in range(fs.num_files())]
        hd = other.add_torrent(p)
        return wait(lambda: hd.status().is_finished or hd.status().num_peers or hd.connect_peer(("127.0.0.1", self.port)), 20) and \
            wait(lambda: hd.status().is_finished, 20)
