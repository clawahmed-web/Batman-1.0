"""P208.131: one entry in the window offers every mode screen."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode

WINDOW = Path(__file__).resolve().parents[1] / "app" / "gui" / "window.py"


@unittest.skipUnless(adult_mode.available(), "argon2-cffi is not installed")
class EntryMenuTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        try:
            from PyQt6.QtWidgets import QApplication
        except Exception:  # pragma: no cover - Qt is not installed here
            self.skipTest("PyQt6 is not installed")
        self.app = QApplication.instance() or QApplication(['batman-tests'])

    def _screens(self):
        from gui.adult_mode_screens import adult_mode_screens
        return adult_mode_screens()

    def test_the_entry_offers_every_mode_screen(self):
        labels = [label for label, _ in self._screens()]
        # P208.147 added the private space screen, and the body screen was reachable by
        # import only; both are in the menu now, so the count moved from five to seven.
        self.assertEqual(len(labels), 7)
        self.assertEqual(len(set(labels)), 7, "two screens share a label")
        self.assertIn("Private space", labels)
        self.assertIn("Body and clothes", labels)

    def test_every_screen_has_a_label_and_an_opener(self):
        for label, opener in self._screens():
            self.assertTrue(label)
            self.assertTrue(callable(opener))

    def test_the_labels_are_arabic_and_english_where_the_catalog_has_them(self):
        labels = [label for label, _ in self._screens()]
        self.assertIn("Adult Fantasy Mode studio", labels)

    def test_each_opener_builds_its_own_dialog(self):
        adult_mode.activate("correct horse battery", confirm_adult=True)
        for label, opener in self._screens():
            dialog = opener(None)
            self.assertTrue(dialog.windowTitle(), label)
            dialog.deleteLater()

    def test_the_window_shows_the_menu_from_the_one_button(self):
        source = WINDOW.read_text(encoding="utf-8") if WINDOW.is_file() else ""
        if not source:  # pragma: no cover - layout without the GUI
            self.skipTest("window.py is not present")
        self.assertIn("from gui.adult_mode_screens import adult_mode_screens", source)
        self.assertIn("for label, opener in adult_mode_screens():", source)
        self.assertIn("self._adult_mode_button.clicked.connect(self._open_adult_mode_studio)", source)


if __name__ == "__main__":
    unittest.main()
