"""An update bundle can be checked from the screen, and the screen never applies it.

core.component_update can verify a bundle, plan what it would change and apply it with the replaced
files kept in old/. Nothing in the interface reached it, so an update could only be done by hand.

This screen does the half that needs no decision: it verifies every file against the record and
shows the plan. It does not apply anything - applying replaces files on the machine - and the tests
hold both halves of that: the plan is real, and the target install is byte for byte the same after
the screen has looked at a bundle.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from core import component_update, install_manifest, installer

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; update-screen installs it")

RECORD = component_update.RECORD_NAME

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def installed_tree(folder: Path) -> dict:
    return {str(path.relative_to(folder)): path.read_bytes()
            for path in sorted(folder.rglob("*")) if path.is_file()}


class AnUpdateToCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        payload = self.base / "payload"
        (payload / "app").mkdir(parents=True)
        (payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8", newline="\n")
        (payload / "models").mkdir()
        (payload / "models" / "level-a.gguf").write_bytes(b"\x00" * 64)
        self.target = self.base / "installed"
        accepted = {install_manifest.file_digest(path)
                    for path in (payload / "models").rglob("*") if path.is_file()}
        installer.install(payload, self.target, version="1.0", acceptance=accepted)

        self.bundle = self.base / "bundle"
        self.write_bundle("models/level-a.gguf", b"\x01" * 96)

    def tearDown(self):
        self.tmp.cleanup()

    def write_bundle(self, relative, data, *, version="2.0", component="model"):
        path = self.bundle / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        (self.bundle / RECORD).write_text(json.dumps({
            "name": "level-a", "component": component, "version": version,
            "files": [{"path": relative, "size": len(data),
                       "sha256": install_manifest.file_digest(path)}],
        }, indent=2), encoding="utf-8")
        return path


@NEEDS_QT
class TheScreen(AnUpdateToCheck):
    def setUp(self):
        super().setUp()
        qt_app()
        from gui.update_screen import UpdateScreen
        self.screen = UpdateScreen(target=self.target)

    def tearDown(self):
        self.screen.close()
        super().tearDown()

    def test_an_intact_bundle_says_what_it_is_and_what_it_would_change(self):
        result = self.screen.check(self.bundle)

        self.assertTrue(result["ok"], result)
        self.assertIn("Intact", self.screen.verdict())
        said = self.screen.detail()
        self.assertIn("1.0 -> 2.0", said)
        self.assertIn("replaced: 1", said)
        self.assertIn("models/level-a.gguf", said)

    def test_the_screen_says_in_its_own_words_that_it_has_not_applied_anything(self):
        self.screen.check(self.bundle)
        self.assertIn("Nothing has been applied", self.screen.detail())

    def test_checking_a_bundle_does_not_change_the_install(self):
        before = installed_tree(self.target)

        self.screen.check(self.bundle)

        self.assertEqual(installed_tree(self.target), before,
                         "looking at a bundle changed the install")

    def test_a_bundle_with_changed_bytes_is_refused_and_names_the_file(self):
        (self.bundle / "models" / "level-a.gguf").write_bytes(b"\x02" * 96)

        result = self.screen.check(self.bundle)

        self.assertFalse(result["ok"])
        self.assertIn("Refused", self.screen.verdict())
        self.assertIn("models/level-a.gguf", self.screen.detail())
        self.assertIsNone(self.screen.plan())

    def test_a_folder_that_is_not_a_bundle_is_refused_with_the_reason(self):
        empty = self.base / "empty"
        empty.mkdir()
        result = self.screen.check(empty)

        self.assertFalse(result["ok"])
        self.assertIn(RECORD, result["error"])

    def test_a_bundle_older_than_the_install_is_refused_after_it_verifies(self):
        self.write_bundle("models/level-a.gguf", b"\x03" * 32, version="0.5")

        result = self.screen.check(self.bundle)

        self.assertFalse(result["ok"])
        self.assertIn("Intact", self.screen.verdict())
        self.assertIn("cannot take it back", self.screen.verdict())


if __name__ == "__main__":
    unittest.main()
