"""P208.152: the character in the corner, the pages in front, and the person moving between them.

What Ahmed asked for, held as behaviour:

- the character is small and sits in the right corner;
- it stays there when pages open, when they change and when they are cleared - it is the frame;
- the pages carry text and a picture, one at a time;
- he can go to the next page and clear them all.
"""
import tempfile
import unittest
from pathlib import Path

try:  # PyQt6 is a desktop-only dependency
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication, QLabel

from gui.corner_companion import CORNER_HEIGHT, CORNER_WIDTH, CornerCompanion, Page
from core.i18n import t


def pages():
    return [Page(title="Ahmed Zewail", text="an Egyptian chemist, Nobel prize 1999"),
            Page(title="His work", text="femtochemistry: reactions in a femtosecond"),
            Page(title="Later years", text="he taught in California and in Egypt")]


class ShapeTests(unittest.TestCase):
    def test_a_page_says_what_it_is_about(self):
        with self.assertRaises(ValueError):
            Page(title="  ")


class ScreenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def build(self, **kwargs):
        values = {"character": "Mira", "pages": pages()}
        values.update(kwargs)
        widget = CornerCompanion(**values)
        self.addCleanup(widget.deleteLater)
        return widget

    def test_the_character_sits_in_a_small_corner(self):
        widget = self.build()
        self.assertEqual(widget.corner_size(), (CORNER_WIDTH, CORNER_HEIGHT))
        self.assertLess(CORNER_WIDTH, 400)

    def test_the_first_page_is_in_front_of_it(self):
        widget = self.build()
        self.assertIn("Zewail", widget.title_text())
        self.assertIn("Nobel", widget.body_text())

    def test_the_next_page_changes_what_is_in_front(self):
        widget = self.build()
        self.assertEqual(widget.next_page(), 1)
        self.assertIn("femtochemistry", widget.body_text())

    def test_the_pages_come_back_to_the_first_after_the_last(self):
        widget = self.build()
        widget.next_page()
        widget.next_page()
        self.assertEqual(widget.next_page(), 0)

    def test_clearing_the_pages_leaves_the_character_where_it_was(self):
        widget = self.build()
        widget.clear_pages()
        self.assertEqual(widget.pages(), [])
        self.assertEqual(widget.corner_size(), (CORNER_WIDTH, CORNER_HEIGHT))
        # No picture means the corner says so, and the name keeps its own line under it
        # rather than being written twice in the same corner.
        self.assertEqual(widget.corner_picture(), t("corner.no_picture"))
        self.assertIn("Mira", [label.text() for label in widget.findChildren(QLabel)])

    def test_clearing_the_pages_says_there_are_none(self):
        widget = self.build()
        widget.clear_pages()
        self.assertEqual(widget.showing(), -1)
        self.assertTrue(widget.title_text())

    def test_a_picture_that_is_not_there_leaves_the_name(self):
        widget = self.build(picture="/nowhere/at/all.png")
        # The picture slot says it has no picture; the name is still written once, below it.
        self.assertEqual(widget.corner_picture(), t("corner.no_picture"))
        self.assertIn("Mira", [label.text() for label in widget.findChildren(QLabel)])

    def test_a_picture_that_is_there_is_shown(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "face.png"
            from PyQt6.QtGui import QImage

            image = QImage(20, 20, QImage.Format.Format_RGB32)
            image.fill(0xFF0000)
            image.save(str(path))
            widget = self.build(picture=str(path))
            self.assertEqual(widget.corner_picture(), "picture")

    def test_a_page_picture_that_is_not_there_shows_nothing(self):
        widget = self.build(pages=[Page(title="a page", text="text", image="/nowhere.png")])
        self.assertIn("text", widget.body_text())

    def test_the_window_says_which_pages_it_holds(self):
        widget = self.build()
        self.assertEqual(len(widget.pages()), 3)

    def test_a_window_with_no_pages_says_so(self):
        widget = self.build(pages=[])
        self.assertEqual(widget.showing(), -1)
        self.assertEqual(widget.pages(), [])


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(Path(__file__).resolve().parents[1].joinpath("app", "gui", "window.py").is_file(),
                     "the window is not here")
class WindowTests(unittest.TestCase):
    """The window can open the results in front of the character, and keeps one of them."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        import tempfile

        from unittest.mock import patch

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        patcher = patch("core.paths.config_dir", return_value=Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        try:
            from gui.window import MainWindow
        except Exception as exc:  # pragma: no cover - a headless box without Qt multimedia
            self.skipTest(f"the window cannot be built here: {exc}")
        try:
            self.window = MainWindow(None)
        except Exception as exc:  # pragma: no cover
            self.skipTest(f"the window cannot be built here: {exc}")
        self.addCleanup(self.window.deleteLater)

    def test_the_results_open_in_front_of_the_character(self):
        self.assertTrue(self.window.show_results("دور لي على أحمد زويل",
                                                 [Page(title="أحمد زويل", text="عالم كيمياء")]))
        corner = self.window.corner_results()
        self.assertIsNotNone(corner)
        self.assertEqual(corner.corner_size(), (CORNER_WIDTH, CORNER_HEIGHT))

    def test_the_space_the_character_left_says_where_it_went(self):
        self.window.show_results("first", pages()[:1])
        self.app.processEvents()
        current = self.window._hud_cam_stack.currentWidget()
        self.assertIs(current, self.window._corner_notice)
        self.assertIn("corner", current.text().lower())

    def test_the_character_comes_back_and_the_notice_goes(self):
        self.window.show_results("first", pages()[:1])
        self.app.processEvents()
        self.window.corner_results().close()
        self.app.processEvents()
        self.assertIsNone(self.window._corner_notice)
        self.assertIn(self.window._hud_cam_stack.currentWidget(),
                      (self.window.hud, self.window._avatar_hud_widget))

    def test_a_second_search_replaces_the_pages_instead_of_stacking_windows(self):
        self.window.show_results("first", [Page(title="one")])
        first = self.window.corner_results()
        self.window.show_results("second", [Page(title="two")])
        self.assertIsNot(self.window.corner_results(), first)

    def test_no_pages_opens_nothing(self):
        self.assertFalse(self.window.show_results("nothing", []))
        self.assertIsNone(self.window.corner_results())


class StaysAboveTheBrowserTests(unittest.TestCase):
    """The tabs open in his real browser, so the character has to stay visible over it."""

    def test_the_corner_window_stays_on_top(self):
        from PyQt6.QtCore import Qt
        from PyQt6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication(['batman-tests'])
        window = CornerCompanion(character="Mira")
        self.assertTrue(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        window.close()
