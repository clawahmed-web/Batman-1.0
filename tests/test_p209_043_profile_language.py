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
        _APP = QApplication.instance() or QApplication(['batman-tests'])
    return _APP


ARABIC_ROWS = [
    {"id": "ar-EG-SalmaNeural", "locale": "ar-EG", "name": "Microsoft Salma", "gender": "Female"},
    {"id": "ar-EG-ShakirNeural", "locale": "ar-EG", "name": "Microsoft Shakir", "gender": "Male"},
    {"id": "ar-SA-ZariyahNeural", "locale": "ar-SA", "name": "Microsoft Zariyah", "gender": "Female"},
    {"id": "ar-SA-HamedNeural", "locale": "ar-SA", "name": "Microsoft Hamed", "gender": "Male"},
    {"id": "en-GB-HollieNeural", "locale": "en-GB", "name": "Microsoft Hollie", "gender": "Female"},
]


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

    def test_a_dialect_is_stored_with_its_region(self):
        profile_language_store.save_profile_language("alfred", "ar-EG")
        self.assertEqual(profile_language_store.get_profile_language("alfred"), "ar-EG")
        self.assertEqual(profile_language_store.language_of("ar-EG"), "ar")

    def test_a_language_without_a_region_is_stored_alone(self):
        profile_language_store.save_profile_language("alfred", "ar")
        self.assertEqual(profile_language_store.get_profile_language("alfred"), "ar")

    def test_a_region_that_is_not_a_region_is_dropped_not_refused(self):
        profile_language_store.save_profile_language("alfred", "ar-")
        self.assertEqual(profile_language_store.get_profile_language("alfred"), "ar")

    def test_a_language_the_system_knows_is_accepted(self):
        """The list is the operating system's, so a code outside our old short list still works."""
        self.assertEqual(profile_language_store.save_profile_language("alfred", "ka"), "ka")
        self.assertEqual(profile_language_store.get_profile_language("alfred"), "ka")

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
    def test_the_default_is_english_and_says_so(self):
        screen = self.overlay()
        try:
            self.assertEqual(screen._language_combo.currentData(), "")
            self.assertIn("english", screen._language_combo.currentText().lower(),
                          "the default must name itself, not leave the person guessing")
            self.assertIn("english", screen._language_note.text().lower())
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_list_is_the_systems_own_not_a_short_list_of_ours(self):
        from core.speech_languages import system_codes

        screen = self.overlay()
        try:
            offered = {screen._language_combo.itemData(i)
                       for i in range(screen._language_combo.count())}
            # English is the first entry (the default), so it is not repeated in the list.
            missing = [code for code in system_codes() if code != "en" and code not in offered]
            self.assertEqual(missing, [], "every language the system knows is offered")
            self.assertGreater(screen._language_combo.count(), 100)
        finally:
            screen.close()

    @NEEDS_QT
    def test_a_language_with_no_voice_says_so_instead_of_speaking_another(self):
        self.catalogue(ARABIC_ROWS)
        screen = self.overlay()
        try:
            screen._language_combo.setCurrentIndex(screen._language_combo.findData("ka"))
            note = screen._language_note.text().lower()
            self.assertIn("no man's voice", note)
            self.assertIn("english will speak instead", note)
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

    def catalogue(self, rows):
        """Make the window believe the live voice catalogue is this."""
        from unittest.mock import patch

        patcher = patch("providers.tts_edge.voice_details", return_value=rows)
        patcher.start()
        self.addCleanup(patcher.stop)

    @NEEDS_QT
    def test_the_dialects_a_language_is_published_in_are_offered(self):
        self.catalogue(ARABIC_ROWS)
        screen = self.overlay()
        try:
            screen._language_combo.setCurrentIndex(screen._language_combo.findData("ar"))
            shown = [(screen._dialect_combo.itemText(i), screen._dialect_combo.itemData(i))
                     for i in range(screen._dialect_combo.count())]
            self.assertIn(("Egypt (AR-EG)", "AR-EG"), shown)
            self.assertIn(("Saudi Arabia (AR-SA)", "AR-SA"), shown)
        finally:
            screen.close()

    @NEEDS_QT
    def test_two_dialects_are_two_different_voices(self):
        self.catalogue(ARABIC_ROWS)
        screen = self.overlay()
        try:
            screen._language_combo.setCurrentIndex(screen._language_combo.findData("ar"))
            egypt = screen._language_note.text()
            screen._dialect_combo.setCurrentIndex(screen._dialect_combo.findData("AR-SA"))
            saudi = screen._language_note.text()
            # Alfred is a man, so Egypt is spoken by Shakir and Saudi Arabia by Hamed.
            self.assertIn("ar-EG-ShakirNeural", egypt)
            self.assertIn("ar-SA-HamedNeural", saudi)
            self.assertNotEqual(egypt, saudi,
                                "two dialects that sound the same make the choice a decoration")
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_dialect_is_what_gets_stored(self):
        self.catalogue(ARABIC_ROWS)
        screen = self.overlay()
        try:
            screen._language_combo.setCurrentIndex(screen._language_combo.findData("ar"))
            screen._dialect_combo.setCurrentIndex(screen._dialect_combo.findData("AR-SA"))
            screen._save()
            self.assertEqual(profile_language_store.get_profile_language("alfred"), "ar-SA")
        finally:
            screen.close()

    @NEEDS_QT
    def test_a_saved_dialect_is_the_one_shown(self):
        self.catalogue(ARABIC_ROWS)
        profile_language_store.save_profile_language("alfred", "ar-sa")
        screen = self.overlay()
        try:
            self.assertEqual(screen._language_combo.currentData(), "ar")
            self.assertEqual(screen._dialect_combo.currentData(), "AR-SA")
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
