"""The language an assistant speaks is kept per assistant, and never borrowed from another.

Each assistant can speak its own language - ALFRED in Arabic, JARVIS in English - and an assistant
with nothing stored follows the default, which is the interface's language. The store is held to
that here: a language is stored for one assistant only, a code the app cannot speak is refused
without writing anything, and a file that cannot be read is preserved rather than replaced.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import paths, profile_language_store, speech_languages

# The language names live in the app's own locales folder. Isolating the config must not blind the
# overlay to them, or every language would show up as a bare code.
REAL_LOCALES = Path(speech_languages.__file__).resolve().parents[1] / "locales"

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; profile-language installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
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
        patch.dict("os.environ", {"LOCALAPPDATA": str(self.root),
                                  "ASSISTANT_LOCALES_DIR": str(REAL_LOCALES)}).start()
        speech_languages._names = None
        self.addCleanup(setattr, speech_languages, "_names", None)
        (self.root / "Batman" / "config").mkdir(parents=True, exist_ok=True)

    @property
    def store(self) -> Path:
        return paths.config_dir() / "batman_profile_languages.json"


class TheStoreTests(IsolatedConfig):
    """What is kept, and what is refused."""

    def test_an_assistant_with_nothing_stored_follows_the_default(self):
        self.assertEqual(profile_language_store.get_profile_language("alfred"), "")

    def test_a_language_is_stored_for_that_assistant_only(self):
        self.assertEqual(profile_language_store.save_profile_language("alfred", "ar"), "ar")
        self.assertEqual(profile_language_store.get_profile_language("alfred"), "ar")
        self.assertEqual(profile_language_store.get_profile_language("jarvis"), "",
                         "an assistant must not inherit another assistant's language")

    def test_a_full_tag_is_stored_as_its_language(self):
        profile_language_store.save_profile_language("alfred", "ar-EG")
        self.assertEqual(profile_language_store.get_profile_language("alfred"), "ar")

    def test_a_language_the_app_cannot_speak_is_refused_and_nothing_is_written(self):
        with self.assertRaises(ValueError):
            profile_language_store.save_profile_language("alfred", "Klingon")
        self.assertFalse(self.store.exists(), "a refused language must not create a file")

    def test_an_unknown_assistant_is_refused(self):
        with self.assertRaises(ValueError):
            profile_language_store.save_profile_language("nobody", "ar")

    def test_clearing_returns_that_assistant_to_the_default(self):
        profile_language_store.save_profile_language("alfred", "ar")
        profile_language_store.clear_profile_language("alfred")
        self.assertEqual(profile_language_store.get_profile_language("alfred"), "")

    def test_two_assistants_can_speak_different_languages(self):
        profile_language_store.save_profile_language("alfred", "ar")
        profile_language_store.save_profile_language("jarvis", "en")
        self.assertEqual(profile_language_store.profile_languages(),
                         {"alfred": "ar", "jarvis": "en"})

    def test_a_file_that_cannot_be_read_is_preserved(self):
        self.store.write_text("{not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            profile_language_store.save_profile_language("alfred", "ar")
        self.assertEqual(self.store.read_text(encoding="utf-8"), "{not json",
                         "an unreadable file must never be overwritten")

    def test_a_file_naming_an_unknown_assistant_is_not_trusted(self):
        self.store.write_text(json.dumps({"nobody": "ar"}), encoding="utf-8")
        self.assertEqual(profile_language_store.get_profile_language("alfred"), "")


class TheOverlayTests(IsolatedConfig):
    """The place a person actually picks the language."""

    def overlay(self, profile_id="alfred"):
        qt_app()
        from gui.overlays import CustomizeOverlay

        return CustomizeOverlay("ALFRED", "Ahmed", "#d4af37", "Puck", "You are Alfred.", "",
                                profile_id=profile_id)

    @NEEDS_QT
    def test_the_default_entry_says_what_the_default_is(self):
        screen = self.overlay()
        try:
            self.assertEqual(screen._language_combo.currentData(), "")
            self.assertIn("interface", screen._language_combo.currentText().lower(),
                          "the default must name itself, not leave the person guessing")
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_languages_are_named_not_shown_as_codes(self):
        screen = self.overlay()
        try:
            labels = [screen._language_combo.itemText(i)
                      for i in range(1, screen._language_combo.count())]
            self.assertIn("Arabic", labels)
            self.assertNotIn("ar", labels)
        finally:
            screen.close()

    @NEEDS_QT
    def test_a_saved_language_is_the_one_shown(self):
        profile_language_store.save_profile_language("alfred", "ar")
        screen = self.overlay()
        try:
            self.assertEqual(screen._language_combo.currentData(), "ar")
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_note_says_the_system_voice_cannot_follow_the_choice(self):
        screen = self.overlay()
        try:
            self.assertIn("system voice", screen._language_note.text().lower())
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_note_names_the_region_a_language_is_spoken_in(self):
        screen = self.overlay()
        try:
            screen._language_combo.setCurrentIndex(screen._language_combo.findData("ar"))
            note = screen._language_note.text()
            self.assertIn("Arabic", note)
            self.assertIn("Egypt", note, "the default region must be said, not left to be discovered")
            self.assertIn("AR-EG", note)
        finally:
            screen.close()

    @NEEDS_QT
    def test_a_missing_voice_catalogue_reads_as_a_quiet_line_not_a_failure(self):
        """A cut connection must not make the window look broken: the default voice still speaks."""
        screen = self.overlay()
        try:
            screen._populate_edge_voices(())
            status = screen._edge_voice_status.text()
            self.assertNotIn("Could not", status)
            self.assertIn("default voice", status.lower())
        finally:
            screen.close()

    @NEEDS_QT
    def test_saving_the_overlay_stores_the_language(self):
        screen = self.overlay()
        try:
            index = screen._language_combo.findData("ar")
            screen._language_combo.setCurrentIndex(index)
            screen._save()
            self.assertEqual(profile_language_store.get_profile_language("alfred"), "ar")
            self.assertEqual(profile_language_store.get_profile_language("jarvis"), "")
        finally:
            screen.close()

    @NEEDS_QT
    def test_going_back_to_the_default_removes_the_stored_language(self):
        profile_language_store.save_profile_language("alfred", "ar")
        screen = self.overlay()
        try:
            screen._language_combo.setCurrentIndex(0)
            screen._save()
            self.assertEqual(profile_language_store.get_profile_language("alfred"), "")
        finally:
            screen.close()
