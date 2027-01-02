"""The machine screen in Arabic: the class, the reasons, the feature names and the two notes.

Every word on this screen came out of `core.lite_mode` and `core.machine_spec` as an English
sentence or an identifier, and five of the screen's own keys had no Arabic at all. The reasons now
carry a key beside the English they always had, the feature names are translated, and the screen
says all of it in the user's language.
"""
from __future__ import annotations

import importlib.util
import re
import unittest
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN_WORD = re.compile(r"^[A-Za-z][A-Za-z'’]*$")
_NAMES = {"MAC", "UDP", "URL", "IP", "CLOUD", "AGENT", "OK", "JSON", "GB", "CPU", "GPU"}
_VALUE_CHARS = re.compile(r"[0-9/:._@→←]")
_APP = None

#: What `machine_spec.spec` reads: memory in megabytes, the core count, and the video memory when
#: something actually reported it.
LITE = {"ram_total_mb": 4096, "cpu_count": 2, "vram_mb": None, "source": "test"}
BIG = {"ram_total_mb": 32768, "cpu_count": 16, "vram_mb": 8192, "source": "test"}


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def english_sentences(text):
    words = []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'-")
        if word and _LATIN_WORD.match(word) and word not in _NAMES and not _VALUE_CHARS.search(word):
            words.append(word)
    if not words:
        return []
    if not _ARABIC.search(text or ""):
        return [" ".join(words)] if len(words) >= 2 else []
    run, found = [], []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'-")
        if word and _LATIN_WORD.match(word) and word not in _NAMES and not _VALUE_CHARS.search(word):
            run.append(word)
            continue
        if len(run) >= 3:
            found.append(" ".join(run))
        run = []
    if len(run) >= 3:
        found.append(" ".join(run))
    return found


def everything_shown(screen):
    from PyQt6.QtWidgets import QWidget

    texts = [screen.windowTitle()]
    for widget in screen.findChildren(QWidget):
        for text in (widget.accessibleName(), widget.accessibleDescription()):
            if text:
                texts.append(text)
        if callable(getattr(widget, "text", None)):
            try:
                value = widget.text()
            except TypeError:
                value = ""
            if isinstance(value, str) and value:
                texts.append(value)
        if callable(getattr(widget, "document", None)):
            try:
                texts.append(widget.toPlainText())
            except Exception:                      # noqa: BLE001
                pass
    return texts


def a_screen(language, snapshot=None):
    from gui.machine_screen import MachineScreen

    qt_app()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return MachineScreen(data=snapshot if snapshot is not None else LITE), patcher


@NEEDS_QT
class TheMachineScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []
        self.screen, patcher = a_screen("ar")
        self._kept.append(self.screen)
        self.addCleanup(patcher.stop)

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_the_summary_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._summary.text()), self.screen._summary.text())

    def test_the_body_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._body.toPlainText()),
                        self.screen._body.toPlainText())

    def test_the_note_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._note.text()), self.screen._note.text())

    def test_every_accessible_name_and_description_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleName() for widget in self.screen.findChildren(QWidget)
                   if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        missing += [widget.accessibleDescription() for widget in self.screen.findChildren(QWidget)
                    if widget.accessibleDescription()
                    and not _ARABIC.search(widget.accessibleDescription())]
        self.assertEqual(missing, [])

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class TheReasonsAreArabicAndTheFactsSurvive(unittest.TestCase):
    def setUp(self):
        self._kept = []

    def screen(self, snapshot=None):
        screen, patcher = a_screen("ar", snapshot)
        self.addCleanup(patcher.stop)
        self._kept.append(screen)
        return screen

    def test_a_lite_machine_lists_what_goes_off_in_arabic(self):
        body = self.screen(LITE)._body.toPlainText()
        self.assertTrue(_ARABIC.search(body), body)
        self.assertNotIn("needs the memory", body)
        self.assertNotIn("chat_with_local_model", body)

    def test_a_full_machine_says_everything_stays_on_in_arabic(self):
        body = self.screen(BIG)._body.toPlainText()
        self.assertTrue(_ARABIC.search(body), body)

    def test_the_numbers_are_still_there(self):
        summary = self.screen(LITE)._summary.text()
        self.assertIn("4", summary)
        self.assertIn("2", summary)


@NEEDS_QT
class NoEnglishSentenceSurvivesInArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []

    def screen(self, snapshot=None):
        screen, patcher = a_screen("ar", snapshot)
        self.addCleanup(patcher.stop)
        self._kept.append(screen)
        return screen

    def assert_no_english(self, screen):
        offenders = []
        for text in everything_shown(screen):
            offenders.extend(english_sentences(text))
        self.assertEqual(offenders, [], f"English inside an Arabic screen: {offenders}")

    def test_a_lite_machine(self):
        self.assert_no_english(self.screen(LITE))

    def test_a_full_machine(self):
        self.assert_no_english(self.screen(BIG))


class TheReasonsCarryKeys(unittest.TestCase):
    def test_a_lite_decision_keeps_its_english_and_gains_a_key(self):
        from core import lite_mode, machine_spec

        decided = lite_mode.decide(machine_spec.spec(dict(LITE)))
        self.assertTrue(decided["off"])
        feature = next(iter(decided["off"]))
        self.assertIn("needs the memory", decided["off"][feature])
        self.assertEqual(decided["off_keys"][feature], {"key": f"machine.off.{feature}", "values": {}})

    def test_a_full_decision_says_on_and_carries_a_key(self):
        from core import lite_mode, machine_spec

        decided = lite_mode.decide(machine_spec.spec(dict(BIG)))
        feature = next(iter(decided["on"]))
        self.assertEqual(decided["on_keys"][feature], {"key": "machine.on.full", "values": {}})

    def test_the_report_carries_the_two_note_keys(self):
        from core import machine_spec

        report = machine_spec.report(dict(LITE))
        self.assertEqual(report["gpu_note_key"], "machine.gpu_unknown")
        self.assertEqual(report["enforced_note_key"], "machine.not_enforced")


@NEEDS_QT
class TheEnglishMachineScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        screen, patcher = a_screen("en")
        self._kept = [screen]
        self.addCleanup(patcher.stop)
        self.assertEqual(screen.windowTitle(), "This machine")
        self.assertTrue(screen._summary.text().startswith("Class: lite"), screen._summary.text())
        self.assertIn("chat_with_local_model: a local model needs the memory",
                      screen._body.toPlainText())


if __name__ == "__main__":
    unittest.main()
