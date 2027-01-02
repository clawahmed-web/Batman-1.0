"""cost_privacy reaches a screen, and the screen says only what it knows.

Ahmed's rule of 31 Dec: nothing counts as done until the interface reaches it. The two things this
suite protects hardest are the two silences: no invented price, no invented retention period.
"""
from __future__ import annotations

import importlib.util
import unittest

from core import cost_privacy

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; cost-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


class LocalTests(unittest.TestCase):
    """Pure logic: it lives in core, so this half runs on a runner with no Qt."""

    def test_localhost_is_this_machine(self):
        is_local = cost_privacy.is_local

        for url in ("http://localhost:11434", "http://127.0.0.1:1234/v1", "http://[::1]:8000"):
            with self.subTest(url=url):
                self.assertTrue(is_local(url))

    def test_a_provider_host_is_not_this_machine(self):
        is_local = cost_privacy.is_local

        self.assertFalse(is_local("https://api.example.com/v1"))
        self.assertFalse(is_local(""))


class AdviceTests(unittest.TestCase):
    def test_a_local_model_costs_nothing_and_stays_here(self):
        advice_for = cost_privacy.advice_for
        advice = advice_for("http://localhost:11434", "llama3")
        self.assertFalse(advice.leaves_device)
        self.assertEqual(advice.cost, 0.0)

    def test_a_cloud_model_says_where_it_goes_and_that_the_price_is_unknown(self):
        advice_for = cost_privacy.advice_for
        advice = advice_for("https://api.example.com/v1", "some-model")
        self.assertTrue(advice.leaves_device)
        self.assertEqual(advice.where, "api.example.com")
        self.assertIsNone(advice.cost)
        self.assertIn("مفيش سعر مسجّل", " ".join(advice.notes))

    def test_an_unknown_retention_is_said_in_words_not_guessed(self):
        advice_for = cost_privacy.advice_for
        advice = advice_for("https://api.example.com/v1", "some-model")
        self.assertEqual(advice.retention, cost_privacy.UNKNOWN)
        self.assertIn("مدة الاحتفاظ مش معلنة", advice.text())

    def test_the_advice_never_invents_a_number(self):
        advice_for = cost_privacy.advice_for
        advice = advice_for("https://api.example.com/v1", "some-model")
        self.assertFalse(advice.known())


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    def screen(self, base_url, model):
        from gui.cost_screen import CostScreen

        qt_app()
        return CostScreen(base_url=base_url, model=model)

    def test_the_screen_says_where_the_words_go(self):
        screen = self.screen("https://api.example.com/v1", "some-model")
        self.assertIn("some-model", screen.where_text())
        self.assertIn("api.example.com", screen.where_text())
        screen.close()

    def test_the_screen_lists_the_notes(self):
        screen = self.screen("https://api.example.com/v1", "some-model")
        self.assertIn("•", screen.notes_text())
        screen.close()

    def test_a_local_model_reads_as_on_this_machine(self):
        screen = self.screen("http://127.0.0.1:11434", "llama3")
        self.assertIn("على الجهاز", screen.where_text())
        screen.close()


@NEEDS_QT
class ReachableTests(unittest.TestCase):
    def test_the_setup_drawer_offers_the_button(self):
        import inspect

        qt_app()
        from gui import window as window_module

        source = inspect.getsource(window_module.MainWindow._build_quick_drawer)
        self.assertIn("COST & PRIVACY", source)
        self.assertIn("self._open_cost", source)

    def test_the_opener_builds_the_screen(self):
        from PyQt6.QtWidgets import QWidget
        from gui import window as window_module

        qt_app()

        class Log:
            def append_log(self, text):
                pass

        class Stub(QWidget):
            def __init__(self):
                super().__init__()
                self._log = Log()
                self._cost_screen = None

        stub = Stub()
        window_module.MainWindow._open_cost(stub)
        self.assertIsNotNone(stub._cost_screen)
        self.assertTrue(stub._cost_screen.where_text())
        stub._cost_screen.close()
        stub.close()
