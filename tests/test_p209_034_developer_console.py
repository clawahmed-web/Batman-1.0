"""The developer console says what a plugin may ask for, and checks a folder without touching it.

The matrix asked for a developer console; the capability vocabulary and the manifest rules existed
in core and nothing showed them, so a plugin author had to read two modules to learn why a folder
was refused. This is the screen.

Two rules are held here: the capability list is built from core.capabilities rather than typed out
(a capability added there appears here), and looking at a plugin folder never changes it - the test
compares the folder's contents before and after the check.
"""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

from core import capabilities, plugin_sdk

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; developer-console installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def snapshot(folder: Path) -> dict:
    return {path.name: path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}


@NEEDS_QT
class TheCapabilityList(unittest.TestCase):
    def setUp(self):
        qt_app()
        from gui.developer_console import DeveloperConsole
        self.screen = DeveloperConsole()

    def tearDown(self):
        self.screen.close()

    def test_every_capability_in_the_vocabulary_is_listed(self):
        text = self.screen.capabilities_text()
        for capability in capabilities.CAPABILITIES:
            self.assertIn(capability, text)

    def test_the_ones_that_need_approval_are_marked(self):
        text = self.screen.capabilities_text()
        for line in text.splitlines():
            capability = line.split()[0]
            if capability in capabilities.DANGEROUS:
                self.assertIn("APPROVAL", line, f"{capability} is dangerous and not marked")
            else:
                self.assertIn("plain", line, f"{capability} is marked as needing approval")

    def test_the_list_names_the_tools_that_declare_each_capability(self):
        text = self.screen.capabilities_text()
        for tool in ("file_controller", "send_message"):
            self.assertIn(tool, text)


@NEEDS_QT
class CheckingAFolder(unittest.TestCase):
    def setUp(self):
        qt_app()
        from gui.developer_console import DeveloperConsole
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.screen = DeveloperConsole()

    def tearDown(self):
        self.screen.close()
        self.tmp.cleanup()

    def test_a_good_folder_reports_what_the_manifest_says(self):
        plugin_sdk.scaffold(self.folder / "good", name="good", description="reads things")
        result = self.screen.check(self.folder / "good")

        self.assertTrue(result["ok"], result)
        said = self.screen.verdict()
        self.assertIn("good", said)
        self.assertIn("0.1.0", said)
        self.assertIn("read_files", said)

    def test_a_bad_folder_says_what_is_wrong_and_changes_nothing(self):
        broken = self.folder / "broken"
        broken.mkdir()
        (broken / "plugin.json").write_text('{"name": "Broken!"}', encoding="utf-8")
        before = snapshot(broken)

        result = self.screen.check(broken)

        self.assertFalse(result["ok"])
        self.assertIn("refused", self.screen.verdict().lower())
        self.assertEqual(snapshot(broken), before, "the check wrote to the folder it looked at")

    def test_a_folder_with_no_manifest_is_refused_rather_than_read_as_empty(self):
        empty = self.folder / "empty"
        empty.mkdir()
        result = self.screen.check(empty)
        self.assertFalse(result["ok"])
        self.assertIn("plugin.json", result["error"])


if __name__ == "__main__":
    unittest.main()
