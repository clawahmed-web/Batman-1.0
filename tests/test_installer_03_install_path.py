"""Installer patch 3: a per-user install, offline, with nothing to do by hand."""
import ast
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import install_manifest, installer


class InstallPathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        (self.payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8")
        (self.payload / "assets").mkdir()
        (self.payload / "assets" / "icon.png").write_bytes(b"\x89PNG")
        self.target = self.base / "installed"

    def test_the_default_target_is_a_per_user_folder(self):
        with patch.dict("os.environ", {"LOCALAPPDATA": str(self.base / "local")}):
            self.assertEqual(installer.default_target(), self.base / "local" / "BATMAN")
        # No LOCALAPPDATA: fall back to the home folder, never to a system folder.
        without = {key: value for key, value in __import__("os").environ.items()
                   if key != "LOCALAPPDATA"}
        with patch.dict("os.environ", without, clear=True):
            target = installer.default_target()
            self.assertEqual(target.name, "BATMAN")
            self.assertNotIn("Program Files", str(target))
            self.assertNotIn("System32", str(target))

    def test_a_plan_lists_every_payload_file_and_writes_nothing(self):
        plan = installer.plan(self.payload, self.target, version="1.0")
        self.assertEqual([item["path"] for item in plan["files"]], ["app/main.py", "assets/icon.png"])
        self.assertFalse(self.target.exists())

    def test_apply_writes_the_files_and_then_the_manifest(self):
        result = installer.install(self.payload, self.target, version="1.0")
        self.assertEqual(result["files_written"], 2)
        self.assertTrue((self.target / "app" / "main.py").is_file())
        manifest = install_manifest.read(self.target / install_manifest.MANIFEST_NAME)
        self.assertEqual(len(manifest["files"]), 2)

    def test_a_fresh_install_verifies_clean(self):
        installer.install(self.payload, self.target, version="1.0")
        manifest = install_manifest.read(self.target / install_manifest.MANIFEST_NAME)
        report = install_manifest.verify(self.target, manifest)
        self.assertEqual(report["counts"][install_manifest.OK], 2)
        self.assertEqual(sum(report["counts"].values()), 2)

    def test_installing_again_over_the_same_version_is_allowed(self):
        installer.install(self.payload, self.target, version="1.0")
        again = installer.install(self.payload, self.target, version="1.0")
        self.assertEqual(again["files_written"], 2)
        self.assertTrue(again["target"])

    def test_another_version_is_refused_without_upgrade(self):
        installer.install(self.payload, self.target, version="1.0")
        with self.assertRaises(installer.InstallError):
            installer.install(self.payload, self.target, version="2.0")
        with self.assertRaises(installer.InstallError):
            installer.plan(self.payload, self.target, version="2.0")

    def test_an_upgrade_is_allowed_when_it_is_asked_for(self):
        installer.install(self.payload, self.target, version="1.0")
        plan = installer.plan(self.payload, self.target, version="2.0", upgrade=True)
        self.assertTrue(plan["upgrade"])
        result = installer.apply(plan, self.payload)
        self.assertEqual(result["version"], "2.0")

    def test_the_install_never_writes_inside_the_payload(self):
        with self.assertRaises(installer.InstallError):
            installer.plan(self.payload, self.payload / "inside", version="1.0")

    def test_user_files_survive_an_install_over_them(self):
        self.target.mkdir(parents=True)
        (self.target / "notes.txt").write_text("mine\n", encoding="utf-8")
        installer.install(self.payload, self.target, version="1.0")
        self.assertEqual((self.target / "notes.txt").read_text(encoding="utf-8"), "mine\n")
        manifest = install_manifest.read(self.target / install_manifest.MANIFEST_NAME)
        self.assertIn("notes.txt", install_manifest.unowned(self.target, manifest))

    def test_a_missing_payload_folder_is_an_error(self):
        with self.assertRaises(installer.InstallError):
            installer.plan(self.base / "nowhere", self.target, version="1.0")

    def test_an_empty_payload_is_an_error(self):
        empty = self.base / "empty"
        empty.mkdir()
        with self.assertRaises(installer.InstallError):
            installer.plan(empty, self.target, version="1.0")

    def test_the_installer_module_cannot_reach_the_network(self):
        source = Path(installer.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        for banned in ("socket", "urllib", "requests", "http", "ftplib", "smtplib"):
            self.assertNotIn(banned, imported)


if __name__ == "__main__":
    unittest.main()
