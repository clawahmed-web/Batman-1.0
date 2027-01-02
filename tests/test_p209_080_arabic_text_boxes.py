"""Every plain-text box in the program starts its Arabic line at the right edge.

A QPlainTextEdit keeps its own direction instead of following the window, so a box nobody told
otherwise lays an Arabic line out from the left: the first word sits at the left edge and the
sentence reads from its last word. Seven screens were in that state.

This measures pixels rather than trusting the setting: the ink of a line has to reach the right
edge of its box and must not begin at the left one.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screens install it")

#: A line that starts with a number, which is the case that reads worst when the box is left-aligned.
ARABIC_LINE = "18 من 18 ميزة شغالة، والباقي محتاج نت."
_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def build(name: str):
    """One screen, built the way its own tests build it, and the box it writes into."""
    from PyQt6.QtCore import QPoint

    qt_app()
    place = Path(tempfile.mkdtemp())
    if name == "status":
        from gui.status_screen import StatusScreen

        screen = StatusScreen(data=lambda: {"internet": True})
        box = screen._body
    elif name == "audit":
        from gui.audit_screen import AuditScreen

        screen = AuditScreen(trail_path=place / "trail.json")
        box = screen._rows
    elif name == "cost":
        from gui.cost_screen import CostScreen

        screen = CostScreen(base_url="http://localhost:11434", model="llama3")
        box = screen._notes
    elif name == "compress":
        from gui.compress_screen import CompressScreen

        screen = CompressScreen(messages=[{"role": "user", "content": "hello"}])
        box = screen._detail
    elif name == "plugin_admin":
        from gui.plugin_admin_screen import PluginAdminScreen

        screen = PluginAdminScreen(state_dir=place / "plugins")
        box = screen._log
    elif name == "assistant_list":
        from gui.assistant_list_screen import AssistantListScreen

        screen = AssistantListScreen(registry_path=place / "assistants.json")
        box = screen._detail
    elif name == "workspace":
        from gui.workspace_screen import WorkspaceScreen

        screen = WorkspaceScreen()
        box = screen._detail
    else:                                              # pragma: no cover - a typo, not a branch
        raise AssertionError(f"no screen called {name}")

    screen.show()
    qt_app().processEvents()
    screen.adjustSize()
    qt_app().processEvents()
    # The box is measured with one known line, so every screen is asked the same question.
    box.setPlainText(ARABIC_LINE)
    qt_app().processEvents()
    return screen, box, box.mapTo(screen, QPoint(0, 0))


def ink_columns(screen, place, box):
    """The first and last pixel column of the box that carries text ink."""
    image = screen.grab().toImage()
    left = right = None
    for x in range(max(place.x(), 0), min(place.x() + box.width(), image.width())):
        for y in range(max(place.y() + 4, 0), min(place.y() + box.height() - 4, image.height())):
            colour = image.pixelColor(x, y)
            if colour.red() + colour.green() + colour.blue() > 300:
                left = x if left is None else left
                right = x
                break
    return left, right


@NEEDS_QT
class EveryArabicTextBoxStartsAtTheRight(unittest.TestCase):
    SCREENS = ("status", "audit", "cost", "compress", "plugin_admin", "assistant_list", "workspace")

    def a_screen(self, name):
        patcher = patch("core.i18n.current", lambda: "ar")
        patcher.start()
        self.addCleanup(patcher.stop)
        screen, box, place = build(name)
        self.addCleanup(screen.close)
        return screen, box, place

    def test_each_box_puts_its_line_at_the_right_edge(self):
        for name in self.SCREENS:
            with self.subTest(screen=name):
                screen, box, place = self.a_screen(name)
                left, right = ink_columns(screen, place, box)
                self.assertIsNotNone(right, f"{name}: the box drew nothing")
                box_right = place.x() + box.width()
                self.assertLessEqual(box_right - right, 40,
                                     f"{name}: the line stops at x={right} of {box_right}, "
                                     f"so it is not at the right edge")
                self.assertGreater(left - place.x(), 20,
                                   f"{name}: the line starts at x={left} of {place.x()}, "
                                   f"so it is laid out from the left")

    def test_english_boxes_are_unchanged(self):
        patcher = patch("core.i18n.current", lambda: "en")
        patcher.start()
        self.addCleanup(patcher.stop)
        screen, box, place = build("status")
        self.addCleanup(screen.close)
        box.setPlainText("18 of 18 features work, the rest need the internet.")
        qt_app().processEvents()
        left, right = ink_columns(screen, place, box)
        self.assertIsNotNone(right)
        self.assertLess(left - place.x(), 40,
                        f"English is no longer laid out from the left: it starts at x={left}")
