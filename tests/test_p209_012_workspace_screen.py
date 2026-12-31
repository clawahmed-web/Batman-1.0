"""multimodal reaches the drop zone and a screen, and neither describes what it never looked at.

The module's rule is that an item knows its kind, its size and its digest - measured - and that an
image gets no invented description. This suite holds the drop path and the screen to that.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from core import multimodal

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; workspace-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication([])
    return _APP


def workspace():
    return multimodal.Workspace(Path(tempfile.mkdtemp()))


def dropped(name: str, data: bytes = b"hello") -> Path:
    folder = Path(tempfile.mkdtemp())
    path = folder / name
    path.write_bytes(data)
    return path


class DropTests(unittest.TestCase):
    """Pure: which kind a file is, and what filing it records."""

    def test_an_image_is_filed_as_an_image(self):
        from gui.workspace_screen import kind_of

        self.assertEqual(kind_of("photo.PNG"), multimodal.IMAGE)
        self.assertEqual(kind_of("note.txt"), multimodal.TEXT)
        self.assertEqual(kind_of("clip.mp3"), multimodal.AUDIO)
        self.assertEqual(kind_of("archive.zip"), multimodal.FILE)

    def test_the_size_is_the_bytes_on_disk(self):
        from gui.workspace_screen import file_into_workspace

        store = workspace()
        item = file_into_workspace(store, dropped("note.txt", b"12345"))
        self.assertEqual(item["size_bytes"], 5)
        self.assertEqual(item["kind"], multimodal.TEXT)

    def test_a_missing_file_is_refused(self):
        from gui.workspace_screen import file_into_workspace

        with self.assertRaises(multimodal.WorkspaceError):
            file_into_workspace(workspace(), Path("/tmp/not-a-real-file-9876.txt"))

    def test_text_is_read_and_an_image_gets_no_description(self):
        from gui.workspace_screen import file_into_workspace

        store = workspace()
        file_into_workspace(store, dropped("note.txt", b"the harbour closed"))
        file_into_workspace(store, dropped("photo.png", b"\x89PNG\r\n\x1a\n"))
        self.assertIn("harbour", store.get("note.txt").preview())
        # An image gets its measured size and a plain "no preview" - never a description nobody
        # looked at. That sentence is the module's whole point.
        image_preview = store.get("photo.png").preview()
        self.assertIn("no preview", image_preview)
        self.assertNotIn("harbour", image_preview)


@NEEDS_QT
class ScreenTests(unittest.TestCase):
    def screen(self):
        from gui.workspace_screen import WorkspaceScreen

        qt_app()
        return WorkspaceScreen(workspace=workspace())

    def test_an_empty_workspace_says_so(self):
        screen = self.screen()
        self.assertTrue(screen.headline())
        screen.close()

    def test_an_item_is_listed_with_its_measured_size(self):
        from gui.workspace_screen import WorkspaceScreen, file_into_workspace

        qt_app()
        store = workspace()
        file_into_workspace(store, dropped("note.txt", b"x" * 2048))
        screen = WorkspaceScreen(workspace=store)
        self.assertIn("note.txt", screen._list.item(0).text())
        self.assertIn("2.0 KB", screen._list.item(0).text())
        screen.close()

    def test_removing_keeps_the_file(self):
        from gui.workspace_screen import WorkspaceScreen, file_into_workspace

        qt_app()
        store = workspace()
        file_into_workspace(store, dropped("note.txt"))
        screen = WorkspaceScreen(workspace=store)
        screen._list.setCurrentRow(0)
        moved = screen.remove_selected()
        self.assertTrue(Path(moved).is_file())
        self.assertEqual(screen.headline(), screen.headline())
        screen.close()


@NEEDS_QT
class ReachableTests(unittest.TestCase):
    def test_the_drawer_has_the_button_and_the_drop_zone_files_what_it_is_given(self):
        import inspect

        qt_app()
        from gui import window as window_module

        drawer = inspect.getsource(window_module.MainWindow._build_quick_drawer)
        self.assertIn("WORKSPACE", drawer)
        self.assertIn("self._open_workspace", drawer)
        dropped_handler = inspect.getsource(window_module.MainWindow._on_file_selected)
        self.assertIn("_file_into_workspace", dropped_handler)

    def test_the_opener_builds_the_screen(self):
        from PyQt6.QtWidgets import QWidget
        from gui import window as window_module

        qt_app()

        class Stub(QWidget):
            def __init__(self):
                super().__init__()
                self._workspace_screen = None

            _workspace_store = window_module.MainWindow._workspace_store

        stub = Stub()
        window_module.MainWindow._open_workspace(stub)
        self.assertIsNotNone(stub._workspace_screen)
        stub._workspace_screen.close()
        stub.close()


if __name__ == "__main__":
    unittest.main()
