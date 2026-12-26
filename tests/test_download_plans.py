import copy
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from lastshelf_plans import Plans


class DownloadPlansTest(unittest.TestCase):
    def setUp(self):
        self.files = {"listas.json": {"quiero": {"book": True}}}
        self.catalog = Mock()
        self.download = Mock()
        self.space = Mock(return_value=None)
        self.plans = self.make_planner()
        self.task = SimpleNamespace(escribir=Mock(), parar=threading.Event())

    def make_planner(self):
        def read(name, default):
            return copy.deepcopy(self.files.get(name, default))

        def write(name, value):
            self.files[name] = copy.deepcopy(value)

        return Plans(read, write, str, lambda: {"piezas": False, "metodo_descarga": "auto"},
                      self.catalog, self.space, lambda: [], self.download)

    def set_part(self):
        self.files["plan.json"] = {
            "reglas": self.plans.final_rules(),
            "resumen": {"part": {"total_books": 2}},
            "torrents": [{"btih": "ABC", "bytes": 12, "archivos": 1}],
        }

    def test_continuation_after_restart_skips_previous_part(self):
        self.set_part()
        self.plans.send(self.task, 0)
        self.download.assert_called_once_with(self.task, 0, {"abc"})
        self.assertEqual(self.files["plan_sent.json"]["torrents"], ["abc"])
        self.assertEqual(self.plans.auto()["books"], 1)

        self.catalog.side_effect = [
            {"trabajo": "next"},
            {"estado": "listo", "resultado": {
                "resumen": {"archivos": 1, "bytes": 13, "torrents": 1},
                "torrents": [{"btih": "DEF0" * 10, "archivos": 1, "claves": ["book"]}],
            }},
        ]
        restarted = self.make_planner()
        restarted.send(self.task, 0)
        self.assertEqual(self.catalog.call_args_list[0].args[1]["skip"], ["abc"])
        self.download.assert_called_with(self.task, 0, {"def0" * 10})
        self.assertEqual(restarted.auto()["books"], 2)
        self.assertNotIn("claves", restarted.summary()["torrents"][0])
        self.assertNotIn("current", restarted.summary()["auto"])

    def test_full_disk_then_changed_rules(self):
        self.set_part()
        self.space.return_value = 11
        self.plans.send(self.task, 0)
        self.assertEqual(self.plans.auto()["state"], "full")
        self.assertNotIn("plan_sent.json", self.files)

        self.files["listas.json"] = {"quiero": {"another": True}}
        self.assertTrue(self.plans.summary()["desactualizado"])
        with self.assertRaises(RuntimeError):
            self.plans.go_on(self.task)
        self.assertEqual(self.plans.auto()["state"], "changed")
        self.assertFalse(self.plans.auto()["on"])
        self.download.assert_not_called()

    def test_first_n_does_not_enable_automatic_continuation(self):
        self.set_part()
        self.plans.send(self.task, 1)
        self.download.assert_called_once_with(self.task, 1)
        self.assertNotIn("plan_auto.json", self.files)
