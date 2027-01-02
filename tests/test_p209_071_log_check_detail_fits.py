"""The box that lists the dirty lines is as tall as the lines in it.

It used to be 180 pixels whatever was in it: two dirty lines left a stretch of empty space under
them, which is the shape Ahmed called primitive. It now fits its content between a floor and a
ceiling, and past the ceiling it scrolls.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def a_screen(language="en"):
    from gui.log_check_screen import LogCheckScreen

    qt_app()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    screen = LogCheckScreen()
    screen.show()
    from PyQt6.QtWidgets import QApplication

    QApplication.processEvents()
    return screen, patcher


def a_log(folder, dirty_lines):
    path = Path(folder) / "app.log"
    rows = [{"event": "update", "status": "ok"}]
    for number in range(dirty_lines):
        rows.append({"event": "turn", "prompt": f"line {number}"})
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
                    encoding="utf-8")
    return path


@NEEDS_QT
class TheBoxFitsWhatIsInIt(unittest.TestCase):
    def setUp(self):
        self._kept = []

    def screen(self, language="en"):
        screen, patcher = a_screen(language)
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self._kept.append(screen)
        return screen

    def height_after(self, dirty_lines, language="en"):
        from PyQt6.QtWidgets import QApplication

        screen = self.screen(language)
        with tempfile.TemporaryDirectory() as folder:
            screen.check(a_log(folder, dirty_lines))
        QApplication.processEvents()
        return screen, screen._detail.height()

    def test_a_clean_file_leaves_the_smallest_box(self):
        from PyQt6.QtWidgets import QApplication

        screen = self.screen()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.log"
            path.write_text('{"event": "update", "status": "ok"}\n', encoding="utf-8")
            screen.check(path)
        QApplication.processEvents()
        self.assertEqual(screen._detail.height(), screen.MIN_DETAIL)

    def test_two_dirty_lines_do_not_leave_a_stretch_of_empty_space(self):
        screen, height = self.height_after(2)
        self.assertLessEqual(height, 150, f"two lines took {height} pixels")
        self.assertGreaterEqual(height, screen.MIN_DETAIL)

    def test_ten_dirty_lines_get_more_room(self):
        screen, height = self.height_after(10)
        self.assertGreater(height, 150, f"ten lines only got {height} pixels")
        self.assertLessEqual(height, screen.MAX_DETAIL)

    def test_a_long_list_stops_at_the_ceiling_and_scrolls(self):
        screen, height = self.height_after(60)
        self.assertEqual(height, screen.MAX_DETAIL)
        self.assertGreater(screen._detail.verticalScrollBar().maximum(), 0,
                           "the box is full and cannot be scrolled, so the last lines are lost")

    def test_the_arabic_screen_fits_the_same_way(self):
        screen, height = self.height_after(2, language="ar")
        self.assertLessEqual(height, 150)
        self.assertGreaterEqual(height, screen.MIN_DETAIL)


if __name__ == "__main__":
    unittest.main()
