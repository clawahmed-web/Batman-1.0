"""P208.124: the app reaches the mode's studio, and only when the mode is on."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode

WINDOW = Path(__file__).resolve().parents[1] / "app" / "gui" / "window.py"


class EntryPointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _source(self) -> str:
        if not WINDOW.is_file():  # pragma: no cover - layout without the GUI
            self.skipTest("window.py is not present")
        return WINDOW.read_text(encoding="utf-8")

    def test_the_window_has_a_mode_button(self):
        self.assertIn('self._adult_mode_button = QPushButton("ADULT MODE")', self._source())
        self.assertIn('setObjectName("adultModeStudioButton")', self._source())

    def test_the_button_opens_the_studio(self):
        source = self._source()
        self.assertIn("self._adult_mode_button.clicked.connect(self._open_adult_mode_studio)", source)
        # P208.131 moved the screen list out of the window: the button now opens the
        # mode's menu, and the studio is one of the screens that menu offers.
        self.assertIn("from gui.adult_mode_screens import adult_mode_screens", source)
        screens = (WINDOW.parent / "adult_mode_screens.py").read_text(encoding="utf-8")
        self.assertIn("from gui.adult_mode_studio import AdultModeStudio", screens)

    def test_the_studio_is_opened_only_after_unlocking(self):
        source = self._source()
        self.assertIn("from gui.adult_mode_dialog import unlock_for_use", source)
        self.assertIn("if not adult_mode.is_unlocked() and not unlock_for_use(self):", source)

    def test_the_button_waits_for_the_mode_to_be_turned_on(self):
        self.assertIn("self._adult_mode_button.setVisible(self._adult_mode_is_on())", self._source())

    def _main_window(self):
        """The window needs the whole app's dependencies; skip where they are absent."""
        try:
            from gui.window import MainWindow
        except ImportError as exc:  # pragma: no cover - depends on the installation
            self.skipTest(f"the window needs {getattr(exc, 'name', 'a dependency')}")
        return MainWindow

    def test_the_button_is_hidden_while_the_mode_is_off(self):
        MainWindow = self._main_window()
        self.assertFalse(MainWindow._adult_mode_is_on(object()))

    def test_the_button_appears_once_the_mode_is_on(self):
        MainWindow = self._main_window()
        adult_mode.activate("correct horse battery", confirm_adult=True)
        self.assertTrue(MainWindow._adult_mode_is_on(object()))


if __name__ == "__main__":
    unittest.main()
