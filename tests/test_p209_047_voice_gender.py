"""An assistant's voice has to be the same kind of person the assistant is.

Alfred Pennyworth is a man, and the first Arabic sentence he spoke came out in a woman's voice -
`ar-EG-SalmaNeural` - which Ahmed heard immediately. The cause was plain: the voice chooser took
the first voice for the language and never looked at whose voice it was.

So the character carries its gender, the chooser honours it, and the screen says which it got. When
a language has no voice of that kind, the chooser returns nothing rather than a voice that is
simply wrong, and the window says so.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import paths, profile_voice_gender_store
from providers import tts_edge

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; voice-gender installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    if _APP is None:
        _APP = QApplication.instance() or QApplication(['batman-tests'])
    return _APP


ROWS = [
    {"id": "ar-EG-SalmaNeural", "locale": "ar-EG", "name": "Microsoft Salma", "gender": "Female"},
    {"id": "ar-EG-ShakirNeural", "locale": "ar-EG", "name": "Microsoft Shakir", "gender": "Male"},
    {"id": "ar-SA-ZariyahNeural", "locale": "ar-SA", "name": "Microsoft Zariyah", "gender": "Female"},
    {"id": "cy-GB-NiaNeural", "locale": "cy-GB", "name": "Microsoft Nia", "gender": "Female"},
]


class TheChooserTests(unittest.TestCase):
    """Which voice a language gets, given whose voice it must be."""

    def test_a_mans_character_gets_a_mans_voice(self):
        self.assertEqual(tts_edge.voice_for_language("ar-EG", ROWS, "male"), "ar-EG-ShakirNeural")

    def test_a_womans_character_gets_a_womans_voice(self):
        self.assertEqual(tts_edge.voice_for_language("ar-EG", ROWS, "female"), "ar-EG-SalmaNeural")

    def test_nothing_said_leaves_the_catalogues_own_choice(self):
        self.assertEqual(tts_edge.voice_for_language("ar-EG", ROWS), "ar-EG-SalmaNeural")

    def test_a_language_with_no_voice_of_that_kind_returns_nothing(self):
        self.assertEqual(tts_edge.voice_for_language("cy", ROWS, "male"), "",
                         "handing back a woman's voice for a man's character is the bug")

    def test_the_gender_of_a_voice_is_known(self):
        self.assertEqual(tts_edge.voice_gender("ar-EG-ShakirNeural", ROWS), "male")
        self.assertEqual(tts_edge.voice_gender("ar-EG-SalmaNeural", ROWS), "female")
        self.assertEqual(tts_edge.voice_gender("not-a-voice", ROWS), "")

    def test_the_dialect_still_wins_over_the_catalogue_order(self):
        self.assertEqual(tts_edge.voice_for_language("ar-SA", ROWS, "female"), "ar-SA-ZariyahNeural")


class IsolatedConfig(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, "_SOURCE_ROOT", self.root / "Batman").start()
        patch.object(paths, "is_compiled", return_value=False).start()
        patch.dict("os.environ", {"LOCALAPPDATA": str(self.root),
                                  "ASSISTANT_LOCALES_DIR": str(Path(tts_edge.__file__).resolve().parents[1] / "locales")}).start()
        (self.root / "Batman" / "config").mkdir(parents=True, exist_ok=True)

    @property
    def store(self) -> Path:
        return paths.config_dir() / "batman_profile_voice_genders.json"


class TheStoreTests(IsolatedConfig):
    def test_every_built_in_carries_its_own_characters_gender(self):
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("alfred"), "male")
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("jarvis"), "male")
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("edith"), "female")
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("friday"), "female")
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("ultron"), "male")
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("vision"), "male")
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("karen"), "female")

    def test_one_assistants_gender_is_not_anothers(self):
        profile_voice_gender_store.save_profile_voice_gender("alfred", "female")
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("alfred"), "female")
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("jarvis"), "male")

    def test_something_that_is_not_a_gender_is_refused_and_nothing_is_written(self):
        with self.assertRaises(ValueError):
            profile_voice_gender_store.save_profile_voice_gender("alfred", "robot")
        self.assertFalse(self.store.exists())

    def test_clearing_goes_back_to_the_characters_own_gender(self):
        profile_voice_gender_store.save_profile_voice_gender("alfred", "female")
        profile_voice_gender_store.clear_profile_voice_gender("alfred")
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("alfred"), "male")

    def test_a_file_that_cannot_be_read_is_preserved(self):
        self.store.write_text("{not json", encoding="utf-8")
        with self.assertRaises(ValueError):
            profile_voice_gender_store.save_profile_voice_gender("alfred", "female")
        self.assertEqual(self.store.read_text(encoding="utf-8"), "{not json")

    def test_a_file_naming_a_gender_the_app_does_not_know_is_not_trusted(self):
        self.store.write_text(json.dumps({"alfred": "robot"}), encoding="utf-8")
        self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("alfred"), "male")


class ThePipelineTests(unittest.TestCase):
    def test_the_edge_voice_accepts_a_gender(self):
        from providers import engine_pipeline

        self.assertTrue(engine_pipeline._accepts_argument(tts_edge.EdgeTTS({}), "gender"))


class TheOverlayTests(IsolatedConfig):
    def overlay(self, profile_id="alfred", name="ALFRED"):
        qt_app()
        from gui.overlays import CustomizeOverlay

        return CustomizeOverlay(name, "Ahmed", "#d4af37", "Puck", "You are Alfred.", "",
                                profile_id=profile_id)

    def catalogue(self, rows):
        patcher = patch("providers.tts_edge.voice_details", return_value=rows)
        patcher.start()
        self.addCleanup(patcher.stop)

    @NEEDS_QT
    def test_a_mans_character_opens_on_a_mans_voice(self):
        screen = self.overlay()
        try:
            self.assertEqual(screen._gender_combo.currentData(), "male")
        finally:
            screen.close()

    @NEEDS_QT
    def test_a_womans_character_opens_on_a_womans_voice(self):
        screen = self.overlay("edith", "EDITH")
        try:
            self.assertEqual(screen._gender_combo.currentData(), "female")
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_note_names_the_voice_and_whose_voice_it_is(self):
        self.catalogue(ROWS)
        screen = self.overlay()
        try:
            screen._language_combo.setCurrentIndex(screen._language_combo.findData("ar"))
            note = screen._language_note.text()
            self.assertIn("ar-EG-ShakirNeural", note)
            self.assertIn("male voice", note)
        finally:
            screen.close()

    @NEEDS_QT
    def test_a_language_with_no_mans_voice_says_so(self):
        self.catalogue(ROWS)
        screen = self.overlay()
        try:
            screen._language_combo.setCurrentIndex(screen._language_combo.findData("cy"))
            note = screen._language_note.text().lower()
            self.assertIn("no man's voice", note)
            self.assertIn("english will speak instead", note)
        finally:
            screen.close()

    @NEEDS_QT
    def test_the_choice_is_stored_with_the_rest(self):
        screen = self.overlay()
        try:
            screen._gender_combo.setCurrentIndex(screen._gender_combo.findData("female"))
            screen._save()
            self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("alfred"), "female")
            self.assertEqual(profile_voice_gender_store.get_profile_voice_gender("jarvis"), "male")
        finally:
            screen.close()
