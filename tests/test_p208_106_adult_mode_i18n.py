"""P208.106: the mode's sentences come from the interface catalog, in Arabic too."""
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from core import i18n

APP = Path(__file__).resolve().parents[1] / "app"
EN = APP / "locales" / "en.json"
AR = APP / "locales" / "ar.json"

MODE_KEYS = (
    "adult_mode.title",
    "adult_mode.intro_activate",
    "adult_mode.intro_unlock",
    "adult_mode.age_confirm",
    "adult_mode.password",
    "adult_mode.password_repeat",
    "adult_mode.activate",
    "adult_mode.unlock",
    "adult_mode.cancel",
    "adult_mode.key_stored",
    "adult_mode.key_needs_storing",
    "adult_mode.passwords_differ",
    "adult_mode.key_continue",
    "adult_mode.key_not_stored_title",
    "adult_mode.key_not_stored_body",
    "adult_mode.recovery_key",
    "adult_mode.cover_title",
    "adult_mode.cover_password",
    "adult_mode.studio_title",
    "adult_mode.studio_locked",
    "adult_mode.studio_world",
    "adult_mode.studio_cast",
    "adult_mode.studio_mode",
    "adult_mode.studio_turn",
    "adult_mode.studio_send",
    "adult_mode.studio_export",
    "adult_mode.studio_need_character",
    "adult_mode.studio_failed",
    "adult_mode.studio_exported",
    "adult_mode.models_title",
    "adult_mode.models_locked",
    "adult_mode.models_registered",
    "adult_mode.models_machine",
    "adult_mode.models_file",
    "adult_mode.models_file_hint",
    "adult_mode.models_agree",
    "adult_mode.models_none",
    "adult_mode.models_need_file",
    "adult_mode.models_refused",
    "adult_mode.models_agreed",
    "adult_mode.world_title",
    "adult_mode.world_locked",
    "adult_mode.world_existing",
    "adult_mode.world_id",
    "adult_mode.world_name",
    "adult_mode.world_locations",
    "adult_mode.world_factions",
    "adult_mode.world_laws",
    "adult_mode.world_timeline",
    "adult_mode.world_timeline_hint",
    "adult_mode.world_save",
    "adult_mode.world_archive",
    "adult_mode.world_saved",
    "adult_mode.world_archived",
    "adult_mode.world_refused",
    "adult_mode.character_title",
    "adult_mode.character_locked",
    "adult_mode.character_existing",
    "adult_mode.character_id",
    "adult_mode.character_name",
    "adult_mode.character_age",
    "adult_mode.character_role",
    "adult_mode.character_speech",
    "adult_mode.character_traits",
    "adult_mode.character_motives",
    "adult_mode.character_limits",
    "adult_mode.character_relations",
    "adult_mode.character_arc",
    "adult_mode.character_save",
    "adult_mode.character_archive",
    "adult_mode.character_saved",
    "adult_mode.character_archived",
    "adult_mode.character_refused",
    "adult_mode.character_age_needed",
    "adult_mode.reader_title",
    "adult_mode.reader_locked",
    "adult_mode.reader_sessions",
    "adult_mode.reader_empty",
    "adult_mode.reader_you",
    "adult_mode.reader_narrator",
    "adult_mode.reader_character",
    "adult_mode.reader_checkpoint",
    "adult_mode.reader_mark",
    "adult_mode.reader_branch",
    "adult_mode.reader_branch_button",
    "adult_mode.reader_export",
    "adult_mode.reader_need_label",
    "adult_mode.reader_marked",
    "adult_mode.reader_need_branch",
    "adult_mode.reader_branched",
    "adult_mode.reader_refused",
)

ARABIC = re.compile(r"[\u0600-\u06FF]")


def _catalog(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class AdultModeI18nTests(unittest.TestCase):
    def test_every_mode_key_is_in_the_english_catalog(self):
        catalog = _catalog(EN)
        missing = [key for key in MODE_KEYS if not catalog.get(key)]
        self.assertEqual(missing, [])

    def test_arabic_carries_the_same_keys(self):
        english, arabic = _catalog(EN), _catalog(AR)
        self.assertEqual([key for key in MODE_KEYS if not arabic.get(key)], [])
        self.assertEqual([key for key in MODE_KEYS if key not in english], [])

    def test_the_arabic_sentences_are_arabic(self):
        arabic = _catalog(AR)
        for key in MODE_KEYS:
            self.assertRegex(arabic[key], ARABIC, key)

    def test_arabic_is_used_when_the_interface_language_is_arabic(self):
        with patch("core.i18n.current", return_value="ar"):
            self.assertRegex(i18n.t("adult_mode.title"), ARABIC)

    def test_a_language_without_a_catalog_falls_back_to_english(self):
        english = _catalog(EN)["adult_mode.title"]
        with patch("core.i18n.current", return_value="de"):
            self.assertEqual(i18n.t("adult_mode.title"), english)

    def test_an_unknown_key_comes_back_as_itself(self):
        with patch("core.i18n.current", return_value="ar"):
            self.assertEqual(i18n.t("adult_mode.not_a_key"), "adult_mode.not_a_key")

    def test_the_recovery_key_sentence_carries_the_key(self):
        with patch("core.i18n.current", return_value="en"):
            text = i18n.t("adult_mode.recovery_key", key="AAAA-BBBB")
        self.assertIn("AAAA-BBBB", text)
        with patch("core.i18n.current", return_value="ar"):
            arabic = i18n.t("adult_mode.recovery_key", key="AAAA-BBBB")
        self.assertIn("AAAA-BBBB", arabic)
        self.assertRegex(arabic, ARABIC)

    def test_the_entry_screen_has_no_hardcoded_sentences(self):
        source = (APP / "gui" / "adult_mode_dialog.py").read_text(encoding="utf-8")
        self.assertIn('t("adult_mode.title")', source)
        self.assertIn('t("adult_mode.recovery_key", key=key)', source)
        for literal in (
            "Turn on and set password",
            "I confirm that I am 18 years old or older.",
            "The two passwords are not identical.",
            "It is shown once and never again.",
        ):
            self.assertNotIn(literal, source)

    def test_the_cover_has_no_hardcoded_sentences(self):
        source = (APP / "gui" / "adult_mode_lock.py").read_text(encoding="utf-8")
        self.assertIn('t("adult_mode.cover_title")', source)
        self.assertNotIn('QLabel("Adult Fantasy Mode is locked")', source)


if __name__ == "__main__":
    unittest.main()
