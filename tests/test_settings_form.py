# SPDX-License-Identifier: AGPL-3.0-or-later
"""Settings: the form is not touched or saved before your settings arrive, and a late answer does not undo what you chose."""
import os
import shutil
import subprocess
import unittest

PAGE = """
const fields = {}, hears = {}, waiting = [];
const el = id => fields[id] ||= {id, value: "", checked: false, disabled: false, textContent: "", classList: {toggle() {}}, addEventListener(k, f) { (hears[k] ||= []).push(f); }};
const $ = el, document = {querySelectorAll: q => q.split(",").map(el)}, api = () => new Promise(ok => waiting.push(ok));
const unsaved = () => false, cabsFijas = () => {}, t = k => k, calibreNow = () => {}, revisarMetodo = async () => {}, verSeccionQbit = () => {}, verFondo = () => {};
%s
const tick = () => new Promise(r => setTimeout(r)), choose = v => { el("#c-metodo_descarga").value = v; hears.change.forEach(f => f({target: {matches: () => true}})); };
(async () => {
  const seen = [];
  cargarAjustes(); seen.push(el("#c-guardar").disabled, el("#c-metodo_descarga").disabled);
  waiting[0]({metodo_descarga: "qbittorrent"}); await tick();
  seen.push(el("#c-guardar").disabled, el("#c-metodo_descarga").value);
  cargarAjustes(); choose("engine"); waiting[1]({metodo_descarga: "qbittorrent"}); await tick();
  seen.push(el("#c-metodo_descarga").value);
  cargarAjustes(); waiting[2]({metodo_descarga: "auto"}); await tick();
  seen.push(el("#c-metodo_descarga").value);
  console.log(seen.join(" "));
})();
"""


@unittest.skipUnless(shutil.which("node"), "needs Node")
class SettingsFormTest(unittest.TestCase):
    def test_nothing_can_be_saved_before_the_page_is_ready(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui", "settings.html"), encoding="utf-8") as fh:
            page = fh.read()
        for button in ("c-guardar", "c-probar"):
            self.assertRegex(page, f'id="{button}" disabled ')

    def test_the_form_waits_and_keeps_what_you_chose(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui", "settings.js"), encoding="utf-8") as fh:
            code = fh.read()
        a, b = code.index("async function calibreNow"), code.index("// la barra de abajo avisa")
        code = code[:a] + code[b:code.index('$("#c-descartar").onclick')]
        r = subprocess.run(["node", "-e", PAGE % code], capture_output=True, encoding="utf-8")
        self.assertEqual(r.stdout.split(), ["true", "true", "false", "qbittorrent", "engine", "auto"], r.stderr)


if __name__ == "__main__":
    unittest.main()
