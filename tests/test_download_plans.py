import copy
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from lastshelf_plans import Plans, Stopped


class DownloadPlansTest(unittest.TestCase):
    def setUp(self):
        self.files = {"listas.json": {"quiero": {"book": True}}}
        self.catalog = Mock()
        self.download = Mock()
        self.space = Mock(return_value=None)
        self.plans = self.make_planner()
        self.task = SimpleNamespace(write=Mock(), stop=threading.Event())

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

    def answer(self, size=13, **summary):
        self.catalog.side_effect = [{"trabajo": "one"}, {"estado": "listo", "resultado": {
            "resumen": {"archivos": 1, "bytes": size, "torrents": 1, **summary},
            "torrents": [{"btih": "DEF0" * 10, "archivos": 1, "bytes": size, "claves": ["book"]}]}}]

    def test_one_press_makes_the_plan_again_and_downloads(self):
        self.answer()
        self.plans.check_and_send(self.task, 0, False)
        self.download.assert_called_once_with(self.task, 0)
        self.catalog.reset_mock(side_effect=True)
        self.plans.check_and_send(self.task, 0, False)  # nothing changed: it does not ask the catalog again
        self.catalog.assert_not_called()
        self.assertEqual(self.download.call_count, 2)

    def test_one_press_asks_first_when_it_is_big(self):
        """More than 20 GB, whole packages, a plan in parts or more than what fits: nobody has seen that size yet."""
        for size, room, summary in ((21 * 1024 ** 3, None, {}), (3 * 1024 ** 3, 2 * 1024 ** 3, {}), (13, None, {"part": {"total_books": 9}}),
                                    (13, None, {"paquetes_incluidos": {"torrents": 1}})):
            with self.subTest(size=size, summary=summary):
                self.files.pop("plan.json", None)
                self.space.return_value = room
                self.answer(size, **summary)
                self.plans.check_and_send(self.task, 0, False)
                self.download.assert_not_called()
                self.assertEqual(self.task.data, {"confirm": True})

    def test_stop_while_it_checks_downloads_nothing(self):
        self.answer()
        self.task.stop.set()
        with self.assertRaises(Stopped):
            self.plans.check_and_send(self.task, 0, False)
        self.download.assert_not_called()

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

    def test_a_full_disk_goes_on_as_soon_as_there_is_room(self):
        self.set_part()
        self.space.return_value = 11
        self.plans.send(self.task, 0)
        self.assertEqual(self.plans.auto()["state"], "full")
        for room, starts in ((11, 0), (10 ** 12, 1)):
            self.space.return_value, task = room, Mock(active=False)
            with patch("lastshelf_plans.time.sleep", side_effect=[None, KeyboardInterrupt]), self.assertRaises(KeyboardInterrupt):
                self.plans.follow(task)
            self.assertEqual(task.start.call_count, starts)

    def test_first_n_does_not_enable_automatic_continuation(self):
        self.set_part()
        self.plans.send(self.task, 1)
        self.download.assert_called_once_with(self.task, 1)
        self.assertNotIn("plan_auto.json", self.files)
