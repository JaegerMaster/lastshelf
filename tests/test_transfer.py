# SPDX-License-Identifier: AGPL-3.0-or-later
"""The speed at the top of the page also counts the books shared from your own folders."""
import os
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import lastshelf  # noqa: E402


class TransferTest(unittest.TestCase):
    def speed(self, own):
        with patch.dict(lastshelf._ENGINE, m=None), patch.dict(lastshelf._MINE, m=own), \
                patch.object(lastshelf, "config", return_value={}), patch.object(lastshelf, "qbit_used", return_value=False):
            return lastshelf.transfer()

    def test_own_folders_count(self):
        own = Mock()
        own.status.return_value = [{"down": 5, "up": 1000, "peers": 90}, {"down": 0, "up": 19, "peers": 7}]
        self.assertEqual(self.speed(own), {"bajada": 5, "subida": 1019, "pares": 97})

    def test_without_own_folders(self):
        self.assertEqual(self.speed(None), {"bajada": 0, "subida": 0, "pares": 0})


if __name__ == "__main__":
    unittest.main()
