"""P208.126: the model screen shows what a model is, and agrees only to a real file."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_consent as consent, adult_mode_models as models

PROFILE = "explicit-jarvis"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class ModelScreenTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        try:
            from PyQt6.QtWidgets import QApplication
        except Exception:  # pragma: no cover - Qt is not installed here
            self.skipTest("PyQt6 is not installed")
        self.app = QApplication.instance() or QApplication(['batman-tests'])
        adult_mode.activate("correct horse battery", confirm_adult=True)
        self.model_file = self.root / "tiny-story-1b.gguf"
        self.model_file.write_bytes(b"weights")
        self.entry = models.ModelEntry(
            id="tiny-story-1b", publisher="example", revision="r1",
            file_name="tiny-story-1b.gguf", quantization="Q4_K_M", size_bytes=7,
            sha256=hashlib.sha256(b"weights").hexdigest(), architecture="llama",
            tokenizer="sentencepiece", chat_template="chatml", languages=("ar", "en"),
            context_tokens=8192, license="apache-2.0")
        models.add(self.entry)

    def _screen(self):
        from gui.adult_mode_model_screen import AdultModeModelScreen
        return AdultModeModelScreen(profile_id=PROFILE)

    def test_a_locked_mode_shows_only_the_lock(self):
        adult_mode.lock()
        screen = self._screen()
        self.assertIsNotNone(screen._locked)
        self.assertIsNone(screen._models)

    def test_the_registered_model_is_listed_with_its_licence_and_size(self):
        screen = self._screen()
        self.assertEqual(screen._models.count(), 1)
        text = screen._models.itemText(0)
        self.assertIn("apache-2.0", text)
        self.assertIn("7 B", text)

    def test_the_machine_suggestion_is_shown(self):
        screen = self._screen()
        self.assertIn("Suggested level", screen._machine.toPlainText())

    def test_agreeing_without_a_file_changes_nothing(self):
        screen = self._screen()
        self.assertFalse(screen.agree())
        self.assertFalse(consent.accepted(self.entry))

    def test_agreeing_with_a_matching_file_records_it(self):
        screen = self._screen()
        screen._path.setText(str(self.model_file))
        self.assertTrue(screen.agree())
        self.assertTrue(consent.accepted(self.entry))
        self.assertEqual(models.entries()[0].state, "approved")

    def test_agreeing_with_the_wrong_file_is_refused(self):
        other = self.root / "other.gguf"
        other.write_bytes(b"different")
        screen = self._screen()
        screen._path.setText(str(other))
        self.assertFalse(screen.agree())
        self.assertFalse(consent.accepted(self.entry))

    def test_the_screen_title_comes_from_the_catalog(self):
        from core.i18n import t
        self.assertEqual(self._screen().windowTitle(), t("adult_mode.models_title"))


if __name__ == "__main__":
    unittest.main()
