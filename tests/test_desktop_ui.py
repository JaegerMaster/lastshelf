import shutil
import subprocess
import unittest

from lastshelf import ui_page


class DesktopUITest(unittest.TestCase):
    def test_feature_markup_is_assembled(self):
        page = ui_page()
        self.assertNotIn(b"<!-- include:", page)
        for feature in (b'p-buscar', b'p-reglas', b'p-descargar', b'p-mis',
                        b'lector', b'p-guardo', b'p-ajustes'):
            with self.subTest(feature=feature):
                self.assertEqual(page.count(b'id="' + feature + b'"'), 1)

    @unittest.skipUnless(shutil.which("node"), "Node is needed to check JavaScript syntax")
    def test_assembled_javascript(self):
        page = ui_page()
        script = page.split(b"<script>\n", 1)[1].split(b"</script>", 1)[0]
        subprocess.run(["node", "--check"], input=script, check=True)
