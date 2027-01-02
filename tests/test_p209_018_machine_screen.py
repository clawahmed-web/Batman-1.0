"""The machine's class and what it would switch off reach a screen, with the reasons.

core.lite_mode could classify a machine from its numbers and say why each feature goes off, and no
screen showed it. This suite holds the end that now does, and the two honest labels that keep it
from overclaiming: a GPU nobody reported is "not known" rather than "absent", and the decision is
shown as a report because nothing in the app enforces it yet.
"""
from __future__ import annotations

import importlib.util
import unittest

from core import lite_mode, machine_spec

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; machine-screen-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def weak() -> dict:
    return {"cpu_count": 4, "ram_total_mb": 4096, "vram_mb": None, "source": "psutil"}


def strong() -> dict:
    return {"cpu_count": 16, "ram_total_mb": 32 * 1024, "vram_mb": 8192, "source": "psutil"}


class SpecTests(unittest.TestCase):
    """What the screen reads, with no Qt involved."""

    def test_memory_is_reported_in_gigabytes_and_cores_as_they_are(self):
        spec = machine_spec.spec(weak())
        self.assertEqual(spec["memory_gb"], 4.0)
        self.assertEqual(spec["cores"], 4)

    def test_a_gpu_nobody_reported_is_not_the_same_as_no_gpu(self):
        spec = machine_spec.spec(weak())
        self.assertFalse(spec["has_gpu"])
        self.assertTrue(spec["gpu_unknown"])
        self.assertTrue(machine_spec.spec(strong())["has_gpu"])
        self.assertFalse(machine_spec.spec(strong())["gpu_unknown"])

    def test_a_weak_machine_is_classified_lite_and_says_which_features_go(self):
        decided = machine_spec.report(weak())
        self.assertEqual(decided["class"], lite_mode.LITE)
        self.assertEqual(len(decided["off"]), 4)
        for reason in decided["off"].values():
            self.assertTrue(reason.strip())

    def test_a_strong_machine_switches_nothing_off(self):
        decided = machine_spec.report(strong())
        self.assertEqual(decided["class"], lite_mode.FULL)
        self.assertEqual(decided["off"], {})

    def test_the_report_says_it_is_not_enforced(self):
        decided = machine_spec.report(weak())
        self.assertFalse(decided["enforced"])
        self.assertIn("nothing", decided["enforced_note"])

    def test_the_gap_in_the_reading_is_named_in_the_report(self):
        self.assertIn("gap in the reading", machine_spec.report(weak())["gpu_note"])


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    """The screen shows the class, the features and their reasons, and the not-enforced line."""

    def screen(self, data):
        from gui.machine_screen import MachineScreen

        qt_app()
        return MachineScreen(data=data)

    def test_a_lite_machine_lists_every_feature_with_its_reason(self):
        screen = self.screen(weak)
        try:
            body = screen._body.toPlainText()
            self.assertIn("lite", screen._summary.text())
            self.assertIn("chat_with_local_model", body)
            self.assertIn("memory", body)
            self.assertIn("nothing", screen._note.text())
        finally:
            screen.close()

    def test_a_strong_machine_says_nothing_is_switched_off(self):
        screen = self.screen(strong)
        try:
            self.assertIn("full", screen._summary.text())
            self.assertNotIn("chat_with_local_model:", screen._body.toPlainText().split("Stays on")[0])
        finally:
            screen.close()

    def test_a_reading_that_fails_is_said_plainly(self):
        screen = self.screen(lambda: (_ for _ in ()).throw(RuntimeError("the machine said no")))
        try:
            self.assertIn("the machine said no", screen._body.toPlainText())
        finally:
            screen.close()


if __name__ == "__main__":
    unittest.main()
