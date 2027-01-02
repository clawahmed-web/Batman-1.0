"""The speed an assistant speaks at is kept per assistant, and the voice is told it.

A speed is a percentage away from normal, and the store refuses anything outside the range a voice
can still be understood in. It is kept apart from the window on purpose: the number is the same
whatever the screen looks like, so a redesign moves the control without touching the speech.

Nothing here needs a network or a voice package - the rate a voice would be handed is checked on
its own, and the pipeline is asked with a voice that does and does not accept a speed.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import paths, profile_speech_store

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; speaking-speed installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    if _APP is None:
        _APP = QApplication.instance() or QApplication(['batman-tests'])
    return _APP


class IsolatedConfig(unittest.TestCase):
    """A config folder of its own, so no test reads or writes the real one."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, "_SOURCE_ROOT", self.root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict("os.environ", {"LOCALAPPDATA": str(self.root)}).start()
        (self.root / "Batman" / "config").mkdir(parents=True, exist_ok=True)

    @property
    def store(self) -> Path:
        return paths.config_dir() / "batman_profile_speech_speeds.json"


class TheStoreTests(IsolatedConfig):
    """What is kept, and what is refused."""

    def test_an_assistant_with_nothing_stored_speaks_at_normal_speed(self):
        self.assertEqual(profile_speech_store.get_profile_speed("alfred"), 0)

    def test_a_speed_is_kept_for_that_assistant_only(self):
        self.assertEqual(profile_speech_store.save_profile_speed("alfred", 25), 25)
        self.assertEqual(profile_speech_store.get_profile_speed("alfred"), 25)
        self.assertEqual(profile_speech_store.get_profile_speed("jarvis"), 0,
                         "an assistant must not inherit another assistant's speed")

    def test_a_speed_beyond_what_can_be_understood_is_refused_and_nothing_is_written(self):
        for bad in (101, -51, 1000):
            with self.assertRaises(ValueError):
                profile_speech_store.save_profile_speed("alfred", bad)
        self.assertFalse(self.store.exists(), "a refused speed must not create a file")

    def test_a_speed_that_is_not_a_whole_number_is_refused(self):
        for bad in ("25", 25.5, None, True):
            with self.assertRaises(ValueError):
                profile_speech_store.save_profile_speed("alfred", bad)

    def test_the_ends_of_the_range_are_allowed(self):
        self.assertEqual(profile_speech_store.save_profile_speed("alfred", -50), -50)
        self.assertEqual(profile_speech_store.save_profile_speed("alfred", 100), 100)

    def test_clearing_returns_that_assistant_to_normal(self):
        profile_speech_store.save_profile_speed("alfred", 50)
        profile_speech_store.clear_profile_speed("alfred")
        self.assertEqual(profile_speech_store.get_profile_speed("alfred"), 0)

    def test_an_unknown_assistant_is_refused(self):
        with self.assertRaises(ValueError):
            profile_speech_store.save_profile_speed("nobody", 25)

    def test_a_file_that_cannot_be_read_is_preserved(self):
        self.store.write_text("{not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            profile_speech_store.save_profile_speed("alfred", 25)
        self.assertEqual(self.store.read_text(encoding="utf-8"), "{not json")

    def test_a_file_holding_a_speed_out_of_range_is_not_trusted(self):
        self.store.write_text(json.dumps({"alfred": 900}), encoding="utf-8")
        self.assertEqual(profile_speech_store.get_profile_speed("alfred"), 0)


class TheRateTests(unittest.TestCase):
    """The number as the voice's own spelling."""

    def test_a_speed_becomes_a_signed_percentage(self):
        self.assertEqual(profile_speech_store.as_edge_rate(25), "+25%")
        self.assertEqual(profile_speech_store.as_edge_rate(-10), "-10%")
        self.assertEqual(profile_speech_store.as_edge_rate(0), "+0%")

    def test_a_speed_out_of_range_has_no_spelling(self):
        with self.assertRaises(ValueError):
            profile_speech_store.as_edge_rate(400)


class ThePipelineTests(unittest.TestCase):
    """The speed reaches a voice that can take one, and no other."""

    def test_an_edge_voice_accepts_a_rate(self):
        from providers import engine_pipeline, tts_edge

        self.assertTrue(engine_pipeline._accepts_argument(tts_edge.EdgeTTS({}), "rate"))

    def test_a_voice_without_a_rate_is_never_handed_one(self):
        from providers import engine_pipeline

        class Plain:
            def speak(self, text):
                return iter(())

        self.assertFalse(engine_pipeline._accepts_argument(Plain(), "rate"))


class TheOverlayTests(IsolatedConfig):
    """Where a person picks the speed."""

    def overlay(self):
        qt_app()
        from gui.overlays import CustomizeOverlay

        return CustomizeOverlay("ALFRED", "Ahmed", "#d4af37", "Puck", "You are Alfred.", "",
                                profile_id="alfred")

    @NEEDS_QT
    def test_normal_is_the_first_choice_and_says_so(self):
        screen = self.overlay()
        try:
            self.assertEqual(screen._speed_combo.currentData(), 0)
            self.assertIn("normal", screen._speed_combo.currentText().lower())
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_choices_are_percentages_not_bare_numbers(self):
        screen = self.overlay()
        try:
            labels = [screen._speed_combo.itemText(i) for i in range(screen._speed_combo.count())]
            self.assertTrue(any("+25%" in label for label in labels))
            self.assertTrue(any("-25%" in label for label in labels))
        finally:
            screen.close()

    @NEEDS_QT
    def test_saving_stores_the_speed_for_this_assistant_only(self):
        screen = self.overlay()
        try:
            screen._speed_combo.setCurrentIndex(screen._speed_combo.findData(50))
            screen._save()
            self.assertEqual(profile_speech_store.get_profile_speed("alfred"), 50)
            self.assertEqual(profile_speech_store.get_profile_speed("jarvis"), 0)
        finally:
            screen.close()

    @NEEDS_QT
    def test_a_saved_speed_is_the_one_shown(self):
        profile_speech_store.save_profile_speed("alfred", -25)
        screen = self.overlay()
        try:
            self.assertEqual(screen._speed_combo.currentData(), -25)
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_note_says_which_voice_the_speed_applies_to(self):
        screen = self.overlay()
        try:
            self.assertIn("edge", screen._speed_note.text().lower())
        finally:
            screen.close()
