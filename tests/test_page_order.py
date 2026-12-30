# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page: a late answer does not cover a newer one, and what is written in a rule is what gets saved."""
import os
import shutil
import subprocess
import unittest

UI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui")
START = 'const assert = require("assert"), fields = {}, el = id => fields[id] ||= {id, textContent: "", innerHTML: "", classList: {toggle() {}}, querySelector: () => ({insertAdjacentHTML() {}})}, $ = el, t = k => k, esc = String, cargandoHtml = k => k;\n'


def piece(name, start, end):
    with open(os.path.join(UI, name), encoding="utf-8") as fh:
        code = fh.read()
    a = code.index(start)
    return code[a:code.index(end, a)]


@unittest.skipUnless(shutil.which("node"), "needs Node")
class PageOrderTest(unittest.TestCase):
    def node(self, code):
        r = subprocess.run(["node", "-"], input=START + code, capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_searches(self):
        self.node("let ultimaBusqueda = null, shown = [], filters = []; const waiting = {}, paintWantPage = () => {}, pintarFacetas = r => filters.push(r), pintarResultados = () => shown.push(ultimaBusqueda);\n"
                  "const catalogIsBack = () => {}, call = (u, body, signal) => new Promise((ok, no) => waiting[u.split('=')[1]] = {ok, no, signal}), tick = () => new Promise(r => setTimeout(r));\n"
                  + piece("search.js", "let SEARCHES", "async function buscar") + piece("search.js", "function patient", "function pintarResultados") + """
(async () => {
  runSearch("q=slow"); runSearch("q=new"); waiting.new.ok("NEW"); await tick(); waiting.slow.ok("OLD"); await tick();
  assert.ok(waiting.slow.signal.aborted && !waiting.new.signal.aborted);
  assert.deepStrictEqual(shown, ["NEW"]); assert.strictEqual(ultimaBusqueda, "NEW");
  runSearch("q=slow"); runSearch("q=new"); waiting.new.ok("NEW"); await tick(); waiting.slow.no(new Error("late")); await tick();
  assert.strictEqual(ultimaBusqueda, "NEW");
  el("#cuenta").textContent = "80"; el("#paginas").innerHTML = "1 2 3"; runSearch("q=bad"); waiting.bad.no(new Error("no answer")); await tick();
  assert.strictEqual(ultimaBusqueda, null); assert.strictEqual(el("#cuenta").textContent + el("#paginas").innerHTML, "");
  assert.deepStrictEqual(filters.at(-1), {}); assert.match(el("#resultados").innerHTML, /no answer.*data-again/);
})();""")

    def test_rules(self):
        self.node(piece("rules.js", "const NUMERICAS", "async function cargarReglas") + piece("rules.js", "const numberOf", "$(\"#p-reglas\").addEventListener")
                  + piece("rules.js", "function wrongConditions", "$(\"#guardar-reglas\")") + """
let rule;
const document = {querySelectorAll: () => [{dataset: {sec: "incluir"}, querySelectorAll: () => rule}]};
const cond = (k, v) => { const box = {value: v, classList: {toggle() {}}, setAttribute() {}}; return {querySelector: q => q === "[data-campo]" ? {value: k} : box}; };
const read = (...cs) => { rule = cs.map(c => cond(...c)); return [leerReglasDelFormulario().incluir[0], wrongConditions().length]; };
assert.deepStrictEqual(read(["anio_min", "from 1990"]), [{anio_min: "from 1990"}, 1]);
assert.deepStrictEqual(read(["anio_min", "1990"], ["tamano_max_mb", "2,5"]), [{anio_min: 1990, tamano_max_mb: 2.5}, 0]);
assert.deepStrictEqual(read(["anio_min", "1990"], ["anio_min", "2000"])[1], 1);
assert.deepStrictEqual(read(["autor", "Asimov"], ["autor", "Le Guin, Asimov"]), [{autor: ["Asimov", "Le Guin"]}, 0]);
assert.deepStrictEqual(read(["autor", ""], ["anio_min", ""]), [{autor: [], anio_min: ""}, 0]);
""")


if __name__ == "__main__":
    unittest.main()
