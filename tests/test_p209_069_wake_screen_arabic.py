"""The wake screen in Arabic: the title, the button, the caveat, the route and every word heard.

The screen exists so a person can check what pressing the button would send, and then read what it
answered. It was English end to end, including the sentence under the button and the accessible
names, which a blind person hears instead of seeing the words.

The answer to a send is a key, not a sentence: a sender that reports "the magic packet left this
machine" would put English inside an Arabic screen, so `cloud.wake_outcome` answers with a key and
the values, and the screen says it in the user's language.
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
#: Words that are a name, not a sentence: they may sit inside an Arabic line as they are.
_NAMES = {"MAC", "UDP", "URL", "IP", "CLOUD", "AGENT", "OK"}
#: Characters that make a token a value rather than a word: an address, a path, a version.
_VALUE_CHARS = re.compile(r"[0-9/:._@→←]")
_APP = None

_MAC = {"wake_mac": "aa:bb:cc:dd:ee:ff", "wake_host": "192.168.1.20", "wake_port": 9}
_URL = {"wake_url": "https://wake.example.test/poke"}


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def latin_sentences(text):
    """Every run of three or more Latin words in a row: a sentence, not a value."""
    found, run = [], []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'")
        if not word:
            continue
        if word in _NAMES or _VALUE_CHARS.search(word) or not _LATIN_WORD.match(word):
            if len(run) >= 3:
                found.append(" ".join(run))
            run = []
            continue
        run.append(word)
    if len(run) >= 3:
        found.append(" ".join(run))
    return found


def everything_shown(screen):
    """Every word on the screen a person can see or hear."""
    from PyQt6.QtWidgets import QWidget

    texts = [screen.windowTitle()]
    for widget in screen.findChildren(QWidget):
        for text in (widget.accessibleName(), widget.accessibleDescription()):
            if text:
                texts.append(text)
        for getter in ("text", "placeholderText"):
            method = getattr(widget, getter, None)
            if callable(method):
                try:
                    value = method()
                except TypeError:
                    continue
                if isinstance(value, str) and value:
                    texts.append(value)
        document = getattr(widget, "document", None)
        if callable(document):
            try:
                texts.append(widget.toPlainText())
            except Exception:                      # noqa: BLE001 — not every widget has text
                pass
    return texts


def a_wake_screen(language, config=None, sender=None):
    from gui.wake_screen import WakeScreen

    qt_app()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return WakeScreen(config=config if config is not None else {}, sender=sender), patcher


@NEEDS_QT
class TheWakeScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []
        self.screen, patcher = a_wake_screen("ar")
        self._kept.append(self.screen)
        self.addCleanup(patcher.stop)

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_the_caveat_under_the_button_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._caveat.text()), self.screen._caveat.text())

    def test_every_accessible_name_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleName() for widget in self.screen.findChildren(QWidget)
                   if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        self.assertEqual(missing, [])

    def test_the_button_description_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen._wake.accessibleDescription()))

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class TheWakeScreenSaysItsOwnSentencesInArabic(unittest.TestCase):
    def screen(self, config, sender=None):
        screen, patcher = a_wake_screen("ar", config=config, sender=sender)
        self.addCleanup(patcher.stop)
        # Qt deletes the widgets as soon as the Python wrapper goes, so keep it alive for the test.
        self._kept = getattr(self, "_kept", [])
        self._kept.append(screen)
        return screen

    def test_the_unset_route_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen({})._route.text()), self.screen({})._route.text())

    def test_the_mac_route_is_arabic_and_still_names_the_mac(self):
        text = self.screen(_MAC)._route.text()
        self.assertTrue(_ARABIC.search(text), text)
        self.assertIn("AA:BB:CC:DD:EE:FF", text)
        self.assertIn("192.168.1.20", text)

    def test_the_url_route_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen(_URL)._route.text()))

    def test_what_the_send_answered_is_arabic(self):
        screen = self.screen(_MAC, sender=lambda cfg: ("wake.sent_mac", {"host": "192.168.1.20",
                                                                       "ports": "9"}))
        text = screen.wake()
        self.assertTrue(_ARABIC.search(text), text)
        self.assertIn("192.168.1.20", text)

    def test_a_url_answer_is_arabic(self):
        screen = self.screen(_URL, sender=lambda cfg: ("wake.sent_url", {"code": 204}))
        text = screen.wake()
        self.assertTrue(_ARABIC.search(text), text)
        self.assertIn("204", text)

    def test_a_refusal_is_arabic(self):
        from core.cloud import WakeRefused

        def refuse(cfg):
            raise WakeRefused("wake.refused_not_set_up")

        screen = self.screen({}, sender=refuse)
        text = screen.wake()
        self.assertTrue(_ARABIC.search(text), text)
        self.assertIn("CLOUD AGENT", text)


@NEEDS_QT
class NoEnglishSentenceSurvivesInArabic(unittest.TestCase):
    """An Arabic screen that carries one whole English sentence is still an English screen."""

    def setUp(self):
        self._kept = []

    def screen(self, config, sender=None):
        screen, patcher = a_wake_screen("ar", config=config, sender=sender)
        self.addCleanup(patcher.stop)
        self._kept.append(screen)
        return screen

    def assert_no_latin_sentence(self, screen):
        offenders = []
        for text in everything_shown(screen):
            offenders.extend(latin_sentences(text))
        self.assertEqual(offenders, [], f"English sentences inside an Arabic screen: {offenders}")

    def test_the_screen_as_it_opens(self):
        self.assert_no_latin_sentence(self.screen(_MAC))

    def test_after_a_send(self):
        # The real path: the screen asks the cloud, which answers with a key and its values. The
        # send_wake stub is the sentence this screen used to show - the one Ahmed caught on the
        # picture - so this test fails on the old screen and passes on the new one.
        screen = self.screen(_MAC)
        with patch("core.cloud.wake_outcome", create=True,
                   new=lambda cfg: ("wake.sent_mac", {"host": "192.168.1.20", "ports": "7, 9"})), \
             patch("core.cloud.send_wake", create=True,
                   new=lambda cfg: "magic packet sent to 192.168.1.20 on UDP 7, 9"):
            screen.wake()
        self.assert_no_latin_sentence(screen)


class TheWakeAnswerCarriesAKey(unittest.TestCase):
    """The send answers with a key so the words can be translated; the English reply is unchanged."""

    def test_a_send_that_is_not_set_up_answers_with_its_key(self):
        from core import cloud

        with self.assertRaises(cloud.WakeRefused) as caught:
            cloud.wake_outcome({})
        self.assertEqual(caught.exception.key, "wake.refused_not_set_up")
        self.assertIn("waking the computer is not set up", str(caught.exception))

    def test_the_assistant_still_gets_the_english_it_always_did(self):
        from core import cloud

        with self.assertRaises(RuntimeError) as caught:
            cloud.send_wake({})
        self.assertIn("waking the computer is not set up", str(caught.exception))

    def test_a_url_that_answers_carries_the_code(self):
        from core import cloud

        class Answer:
            status = 204

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        with patch("urllib.request.urlopen", lambda req, timeout=15: Answer()):
            key, values = cloud.wake_outcome({"wake_url": "https://wake.example.test/poke"})
            english = cloud.send_wake({"wake_url": "https://wake.example.test/poke"})
        self.assertEqual((key, values), ("wake.sent_url", {"code": 204}))
        self.assertEqual(english, "wake URL answered 204")


@NEEDS_QT
class TheEnglishWakeScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        screen, patcher = a_wake_screen("en", config=_MAC)
        self._kept = [screen]
        self.addCleanup(patcher.stop)
        self.assertEqual(screen.windowTitle(), "WAKE THE COMPUTER")
        self.assertEqual(screen._wake.text(), "WAKE IT")
        self.assertTrue(screen._caveat.text().startswith("A magic packet is never answered"))
        self.assertEqual(screen._route.accessibleName(), "How this machine would be woken")
        self.assertTrue(screen._route.text().startswith("Route: magic packet to AA:BB:CC:DD:EE:FF"),
                        screen._route.text())

    def test_the_english_answer_is_the_sentence_it_always_was(self):
        screen, patcher = a_wake_screen("en", config=_MAC,
                                        sender=lambda cfg: ("wake.sent_mac", {"host": "home.example",
                                                                              "ports": "9"}))
        self._kept = [screen]
        self.addCleanup(patcher.stop)
        self.assertEqual(screen.wake(), "Sent: magic packet sent to home.example on UDP 9")


if __name__ == "__main__":
    unittest.main()
