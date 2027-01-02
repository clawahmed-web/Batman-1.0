"""Every separate screen wears the app's dark sheet, and the sheet is really dark.

The HUD is dark and gold. The screens opened from SETUP were plain Qt dialogs, so they came out
white with the system font: in a demo, and to Ahmed, that reads as a different program or as
something broken. gui.dialog_theme holds one sheet; this suite holds the two things that must
stay true - a new QDialog screen cannot ship without it, and the sheet itself renders dark.

The render check grabs a real widget offscreen and reads its pixels, so a sheet that parses but
paints white fails here instead of in a video.
"""
from __future__ import annotations

import importlib.util
import os
import unittest
from pathlib import Path

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_GUI = Path(__file__).resolve().parent.parent / "app" / "gui"

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def dialog_modules() -> list[Path]:
    """Every separate screen: the app opens these from SETUP as their own window.

    They are named *_screen.py, so a new one is covered by this suite the moment it lands - a
    screen that forgets the sheet is white, and white reads as broken.
    """
    found = []
    for path in sorted(_GUI.glob("*_screen.py")):
        if "(QDialog)" in path.read_text(encoding="utf-8", errors="replace"):
            found.append(path)
    return found


class TheSheetItself(unittest.TestCase):
    # The sheet is built from gui.theme's palette, and that module imports PyQt6: on a runner
    # without Qt these skip, exactly like the screens they describe. The scan below needs no Qt.
    @NEEDS_QT
    def test_sheet_uses_the_palette_not_a_copy_of_it(self):
        from gui.theme import C
        from gui.dialog_theme import dark_sheet

        sheet = dark_sheet()
        for colour in (C.BG, C.PANEL, C.PRI, C.TEXT):
            self.assertIn(colour, sheet, f"dark_sheet dropped the palette colour {colour}")

    @NEEDS_QT
    def test_sheet_covers_the_widgets_the_screens_actually_use(self):
        from gui.dialog_theme import dark_sheet

        sheet = dark_sheet()
        for widget in ("QDialog", "QLabel", "QPushButton", "QPlainTextEdit", "QLineEdit",
                       "QComboBox", "QListWidget", "QScrollArea", "QCheckBox"):
            self.assertIn(widget, sheet, f"dark_sheet says nothing about {widget}")


class EveryScreenWearsIt(unittest.TestCase):
    def test_each_dialog_module_applies_the_sheet(self):
        modules = dialog_modules()
        self.assertGreaterEqual(len(modules), 11, "no screens found - the scan is wrong")
        missing = [p.name for p in modules
                   if "dark_sheet()" not in p.read_text(encoding="utf-8", errors="replace")]
        self.assertEqual(missing, [], f"these screens would open white: {missing}")


class ItRendersDark(unittest.TestCase):
    @NEEDS_QT
    def test_a_sheeted_dialog_grabs_dark(self):
        qt_app()
        from PyQt6.QtWidgets import QDialog, QLabel, QVBoxLayout

        from gui.dialog_theme import dark_sheet
        from gui.theme import C

        dialog = QDialog()
        dialog.setStyleSheet(dark_sheet())
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("status"))
        dialog.resize(320, 200)
        dialog.show()
        qt_app().processEvents()
        image = dialog.grab().toImage()

        # Sample well inside the dialog, away from the label and the border.
        pixel = image.pixelColor(300, 180)
        brightness = (pixel.red() + pixel.green() + pixel.blue()) / 3
        self.assertLess(brightness, 60,
                        f"the sheet painted {pixel.name()} - not the app background {C.BG}")
        dialog.close()


if __name__ == "__main__":
    unittest.main()
