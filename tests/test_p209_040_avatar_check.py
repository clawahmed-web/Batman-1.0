"""An avatar file can be checked from the screen before anything is built on it.

core.avatar_export writes a GLB and checks one back, naming what a rig would miss. The writing was
reachable from the studio and the checking was not, so a model could be imported and never checked.

Two answers are held here: a file this app wrote comes back with nothing wrong, and a file that is
not a GLB at all is named rather than accepted. The screen only reads - the file's bytes are the
same after it has looked.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from core import avatar_export

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; avatar-check installs it")

CUBE = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
        (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
FACES = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
         (2, 3, 7), (2, 7, 6), (1, 2, 6), (1, 6, 5), (0, 3, 7), (0, 7, 4)]

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


@NEEDS_QT
class CheckingAnAvatarFile(unittest.TestCase):
    def setUp(self):
        qt_app()
        from gui.avatar_check_screen import AvatarCheckScreen
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.screen = AvatarCheckScreen()

    def tearDown(self):
        self.screen.close()
        self.tmp.cleanup()

    def write(self, name, data) -> Path:
        path = self.folder / name
        path.write_bytes(data)
        return path

    def test_a_file_this_app_wrote_comes_back_with_nothing_wrong(self):
        data = avatar_export.export_glb(CUBE, FACES, name="cube")
        path = self.write("cube.glb", data)

        result = self.screen.check(path)

        self.assertTrue(result["ok"], result)
        self.assertIn("nothing is wrong", self.screen.verdict())
        self.assertEqual(result["bytes"], len(data))

    def test_a_file_that_is_not_a_glb_is_named_rather_than_accepted(self):
        path = self.write("notes.vrm", b"this is not a model at all")

        result = self.screen.check(path)

        self.assertFalse(result["ok"])
        self.assertTrue(self.screen.detail().strip(), "the screen said nothing about the problem")

    def test_a_truncated_file_is_named(self):
        data = avatar_export.export_glb(CUBE, FACES, name="cube")
        path = self.write("cut.glb", data[: len(data) // 2])

        result = self.screen.check(path)

        self.assertFalse(result["ok"])
        self.assertGreaterEqual(len(result["problems"]), 1)

    def test_checking_a_file_does_not_change_it(self):
        data = avatar_export.export_glb(CUBE, FACES, name="cube")
        path = self.write("cube.glb", data)

        self.screen.check(path)

        self.assertEqual(path.read_bytes(), data)

    def test_a_path_that_is_not_there_is_an_answer_not_a_crash(self):
        result = self.screen.check(self.folder / "missing.vrm")

        self.assertFalse(result["ok"])
        self.assertIn("Cannot read", self.screen.verdict())


if __name__ == "__main__":
    unittest.main()
