# SPDX-License-Identifier: AGPL-3.0-or-later
"""What another website open in your browser cannot do with the app."""
import http.client
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402


class OtherWebsitesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, value in (("DATA", folder.name), ("ACCESS", {"usuario": "", "clave": ""})):
            change = patch.object(lastshelf, name, value)
            change.start()
            self.addCleanup(change.stop)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), lastshelf.Local)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.own = f"127.0.0.1:{self.server.server_port}"

    def ask(self, method, path, **headers):
        con = http.client.HTTPConnection(self.own, timeout=20)
        con.request(method, path, "{}" if method == "POST" else None, {k.replace("_", "-"): v for k, v in headers.items()})
        answer = con.getresponse()
        answer.read()
        con.close()
        return answer

    def test_nobody_can_frame_it(self):
        for path in ("/", "/api/lists", "/nope"):
            answer = self.ask("GET", path)
            self.assertEqual(answer.headers["X-Frame-Options"], "SAMEORIGIN")
            self.assertIn("frame-ancestors 'self'", answer.headers.get_all("Content-Security-Policy"))

    def test_foreign_requests(self):
        evil = "https://evil.example"
        for method, path in (("POST", "/api/task/stop"), ("GET", "/api/lists")):
            self.assertEqual(self.ask(method, path).status, 200)
            self.assertEqual(self.ask(method, path, Sec_Fetch_Site="same-origin", Origin="http://" + self.own).status, 200)
            self.assertEqual(self.ask(method, path, Origin="http://" + self.own).status, 200)
            self.assertEqual(self.ask(method, path, Sec_Fetch_Site="cross-site").status, 403)
            self.assertEqual(self.ask(method, path, Origin=evil).status, 403)
            self.assertEqual(self.ask(method, path, Origin="null").status, 403)
            self.assertEqual(self.ask(method, path, Origin="http://127.0.0.1:1").status, 403)
        self.assertEqual(self.ask("GET", "/", Sec_Fetch_Site="cross-site").status, 200)  # a link to the app still opens it

    def test_behind_your_own_proxy(self):
        self.assertEqual(self.ask("POST", "/api/task/stop", Origin="https://books.example", X_Forwarded_Host="books.example").status, 200)
        with patch.dict(os.environ, {"LASTSHELF_ALLOWED_HOSTS": "books.example"}):
            self.assertEqual(self.ask("POST", "/api/task/stop", Origin="https://books.example").status, 200)

    def test_covers_only_from_their_sites(self):
        for good in ("https://libgen.li/a.jpg", "https://m.media-amazon.com/a.jpg", "http://ia800.us.archive.org/x.jpg"):
            self.assertTrue(lastshelf._cover_url(good), good)
        for bad in ("https://amazon.com.evil.example/x.jpg", "https://evilamazon.com/x.jpg", "http://192.168.1.1/x.jpg", "http://127.0.0.1/",
                    "https://libgen.li:8443/x", "https://libgen.li@evil.example/x", "file:///etc/passwd", "http://[::1/x", ""):
            self.assertFalse(lastshelf._cover_url(bad), bad)

    def test_a_cover_cannot_send_us_somewhere_else(self):
        go = lastshelf._CoverRedirect().redirect_request
        old = urllib.request.Request("https://libgen.li/a.jpg")
        self.assertEqual(go(old, Mock(), 302, "", {}, "https://covers.openlibrary.org/b.jpg").full_url, "https://covers.openlibrary.org/b.jpg")
        with self.assertRaises(urllib.error.URLError):
            go(old, Mock(), 302, "", {}, "http://192.168.1.1/admin")


if __name__ == "__main__":
    unittest.main()
