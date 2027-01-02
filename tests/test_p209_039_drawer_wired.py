"""Every screen the matrix calls wired has an entry in the drawer, on the real window.

The rule this project is held to is that nothing counts as done until it has a path in the app. A
screen file can exist, pass its own suite and still be unreachable because nobody added the button -
and that has happened. This suite builds the real MainWindow, opens the drawer, and checks each
screen's entry is there.

It is a wiring check, not a rendering one: it says the door is in the wall, and the screen suites
say what is behind it.
"""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_APP = None
_WINDOW = None

_FACE = Path(__file__).resolve().parent.parent / "app" / "core" / "face_model.obj"

#: What the drawer must offer, in the words the buttons carry.
ENTRIES = (
    "STATUS", "OFFLINE", "THIS MACHINE", "WORKFLOWS", "PLUGIN ADMIN", "COPY SETTINGS",
    "CHECK MY INSTRUCTIONS", "COST", "CHECK THE LAST ANSWER", "COMPRESS", "MEMORY", "LOOK",
    "WAKE THE COMPUTER", "WORKSPACE", "DEVELOPER CONSOLE", "CHECK AN UPDATE", "CHECK A LOG FILE",
    "ASSISTANTS", "BROWSER TABS", "CHECK AN AVATAR FILE", "WHAT MAY BE TOUCHED", "CLOUD MODELS",
    "PEOPLE",
)


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


@NEEDS_QT
class TheDrawerIsWired(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global _WINDOW
        from PyQt6.QtWidgets import QPushButton

        qt_app()
        from gui.window import MainWindow

        cls.window = MainWindow(str(_FACE))
        cls.window.setGeometry(0, 0, 1280, 720)
        cls.window.show()
        qt_app().processEvents()
        cls.window._toggle_drawer(True)
        qt_app().processEvents()
        cls.buttons = [button.text().upper()
                       for button in cls.window.centralWidget().findChildren(QPushButton)]

    @classmethod
    def tearDownClass(cls):
        cls.window.close()

    def test_every_screen_has_an_entry(self):
        missing = [entry for entry in ENTRIES if not any(entry in text for text in self.buttons)]
        self.assertEqual(missing, [], f"these screens have no way in: {missing}")

    def test_the_drawer_is_not_empty(self):
        self.assertGreater(len(self.buttons), 20,
                           "the drawer found almost no buttons - the window did not build")


if __name__ == "__main__":
    unittest.main()
