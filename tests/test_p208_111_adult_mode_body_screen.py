"""P208.111: the body screen — parts, clothes, and the slots he fills.

The screen is only wiring, so these hold the wiring: it shows nothing but the lock while
the mode is locked, it lists the parts and the clothes when it is open, a value it applies
lands in the saved record, a slot it saves is his text and nothing else, and with no model
wired it says so instead of pretending to answer.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:  # PyQt6 is a desktop-only dependency
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication

from core import adult_mode
from core import adult_mode_characters as characters
from core import adult_mode_provider as provider
from core import adult_mode_studio as studio
from gui.adult_mode_body import AdultModeBody

PASSWORD = "correct horse battery"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class BodyScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def open_mode(self):
        adult_mode.activate(PASSWORD, confirm_adult=True)

    def a_character(self, character_id="mira", profile="profile-1"):
        characters.save(characters.Character(
            id=character_id, name="Mira", age_years=29, role="the one who stays",
            profile_id=profile, traits=("quiet",), motives=("to finish the letter",),
            speech_style="short sentences", knowledge_limits=("the letter",),
            relations={}))

    def screen(self, profile="profile-1", character=""):
        panel = AdultModeBody(profile_id=profile, character_id=character)
        self.addCleanup(panel.deleteLater)
        return panel

    def test_while_the_mode_is_locked_the_screen_shows_only_the_lock(self):
        panel = self.screen()
        self.assertIsNone(panel.studio_record())
        self.assertIsNotNone(panel._lock)
        self.assertIsNone(panel._parts)

    def test_the_screen_lists_the_parts_and_the_cast_once_the_mode_is_open(self):
        self.open_mode()
        self.a_character()
        panel = self.screen(character="mira")
        self.assertEqual(panel._parts.count(), len(studio.PART_NAMES))
        self.assertEqual(panel._cast.count(), 1)
        self.assertEqual(panel.studio_record().character_id, "mira")

    def test_a_value_applied_on_the_screen_is_in_the_saved_record(self):
        self.open_mode()
        self.a_character()
        panel = self.screen(character="mira")
        panel._parts.setCurrentRow(studio.PART_NAMES.index("hair"))
        panel._spins["shape"].setValue(35)
        self.assertTrue(panel.apply_values())
        self.assertTrue(panel.save())
        saved = json.loads(studio.store_path("profile-1", "mira").read_text(encoding="utf-8"))
        self.assertEqual(saved["body"]["values"]["hair"]["shape"], 35)

    def test_a_slot_is_his_text_and_nothing_else(self):
        self.open_mode()
        self.a_character()
        panel = self.screen(character="mira")
        index = panel._slot_pick.findData("scene.prompt")
        panel._slot_pick.setCurrentIndex(index)
        panel._slot_text.setPlainText("what he wrote")
        self.assertTrue(panel.save_slot())
        self.assertEqual(panel.studio_record().slot("scene.prompt"), "what he wrote")

    def test_a_click_on_a_layer_takes_it_off_and_the_click_again_puts_it_back(self):
        self.open_mode()
        self.a_character()
        panel = self.screen(character="mira")
        record = panel.studio_record()
        record.outfits.append(studio.Outfit("day", "day clothes", [
            studio.Layer("shirt", "shirt", covers=("chest",))]))
        panel._show_outfits()
        item = panel._outfits.item(0)
        panel._layer_clicked(item)
        self.assertEqual(panel.studio_record().outfit("day").removed(), ["shirt"])
        panel._show_outfits()
        panel._layer_clicked(panel._outfits.item(0))
        self.assertEqual(panel.studio_record().outfit("day").worn(), ["shirt"])

    def test_with_no_model_wired_the_screen_says_so_instead_of_answering(self):
        self.open_mode()
        self.a_character()
        panel = self.screen(character="mira")
        self.assertIsNone(panel.send_turn())
        self.assertTrue(panel._status.text().strip())

    def test_with_a_model_wired_the_screen_sends_what_he_filled(self):
        self.open_mode()
        self.a_character()
        fake = provider.FakeBackend(replies=("answer",))
        wired = studio.StudioBackend(provider.ProviderDescriptor("fake", True, False), fake,
                                     explicit=True)
        panel = AdultModeBody(profile_id="profile-1", character_id="mira", backend=[wired])
        self.addCleanup(panel.deleteLater)
        panel.studio_record().set_slot("scene.prompt", "his words")
        result = panel.send_turn()
        self.assertIsNotNone(result)
        self.assertTrue(result.ok)
        self.assertEqual(len(fake.requests), 1)
        self.assertIn("his words", fake.requests[0].text)


if __name__ == "__main__":
    unittest.main()
