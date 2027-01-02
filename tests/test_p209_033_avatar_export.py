"""A model can leave the app the way it came in, and an export never writes over a file.

Import existed and export did not, so a model could come in and never leave. core.avatar_export
writes the bytes exactly as they were stored, a checksum that can be compared with the original, and
a sidecar saying which profile it came from.

The rule held here is the one the whole project keeps: an export refuses to replace a file that is
already there unless the person said so. A refused export leaves the existing file exactly as it was.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from core import avatar_model_export as avatar_export

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; avatar-export installs it")

_VRM = b"glTF" + bytes(range(32))


class ExportingBytes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_file_written_is_the_file_that_was_exported(self):
        result = avatar_export.export_bytes(_VRM, self.folder / "model.vrm", profile_id="alfred")
        self.assertEqual(Path(result["path"]).read_bytes(), _VRM)
        self.assertEqual(result["sha256"], avatar_export.checksum(_VRM))
        self.assertEqual(result["bytes"], len(_VRM))

    def test_the_sidecar_says_where_it_came_from_and_what_it_is(self):
        result = avatar_export.export_bytes(_VRM, self.folder / "model.vrm", profile_id="alfred")
        record = json.loads(Path(result["sidecar"]).read_text(encoding="utf-8"))
        self.assertEqual(record["profile_id"], "alfred")
        self.assertEqual(record["sha256"], avatar_export.checksum(_VRM))
        self.assertEqual(record["bytes"], len(_VRM))
        self.assertIn("exported", record)

    def test_an_export_refuses_to_write_over_a_file_and_leaves_it_alone(self):
        target = self.folder / "model.vrm"
        target.write_bytes(b"something already here")

        with self.assertRaises(avatar_export.ExportError) as caught:
            avatar_export.export_bytes(_VRM, target)

        self.assertIn("already there", str(caught.exception))
        self.assertEqual(target.read_bytes(), b"something already here")

    def test_an_overwrite_that_was_asked_for_replaces_it(self):
        target = self.folder / "model.vrm"
        target.write_bytes(b"old")
        avatar_export.export_bytes(_VRM, target, overwrite=True)
        self.assertEqual(target.read_bytes(), _VRM)

    def test_a_name_without_the_extension_gets_it(self):
        result = avatar_export.export_bytes(_VRM, self.folder / "model", profile_id="alfred")
        self.assertTrue(result["path"].endswith(".vrm"))

    def test_nothing_to_export_is_refused_rather_than_written(self):
        with self.assertRaises(avatar_export.ExportError):
            avatar_export.export_bytes(b"", self.folder / "model.vrm")
        self.assertEqual(list(self.folder.iterdir()), [])


class _StubStore:
    """The two things export asks a store for. The store's own VRM checks are its own suite."""

    def __init__(self, data, metadata=None):
        self._data = data
        self._metadata = metadata

    def load(self, profile_id):
        return self._data

    def metadata(self, profile_id):
        return self._metadata


class ExportingASavedModel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.store = _StubStore(_VRM, {"expression": "neutral"})

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_saved_model_can_be_exported_byte_for_byte(self):
        result = avatar_export.export_model(self.store, "alfred", self.folder / "out.vrm")

        self.assertEqual(Path(result["path"]).read_bytes(), _VRM)
        self.assertEqual(result["sha256"], avatar_export.checksum(_VRM))

    def test_a_profile_with_no_model_says_so_instead_of_writing_an_empty_file(self):
        with self.assertRaises(avatar_export.ExportError) as caught:
            avatar_export.export_model(_StubStore(None), "alfred", self.folder / "out.vrm")
        self.assertIn("nothing to export", str(caught.exception))
        self.assertFalse((self.folder / "out.vrm").exists())


@NEEDS_QT
class TheStudioButton(unittest.TestCase):
    def test_the_studio_has_an_export_button_next_to_import(self):
        from PyQt6.QtWidgets import QApplication, QPushButton

        _app = QApplication.instance() or QApplication(['batman-tests'])
        from gui.avatar_creator import AvatarCreatorDialog

        dialog = AvatarCreatorDialog()
        names = [b.text() for b in dialog.findChildren(QPushButton)]
        accessible = [b.accessibleName() for b in dialog.findChildren(QPushButton)]
        dialog.close()

        self.assertIn("EXPORT VRM", names)
        self.assertIn("Export VRM avatar", accessible)


if __name__ == "__main__":
    unittest.main()
