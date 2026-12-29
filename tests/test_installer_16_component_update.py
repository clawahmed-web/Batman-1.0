"""Installer patch 13: update one component from a bundle that has to prove itself.

A model or a plugin arrives on its own, so the bundle is the only thing standing
between a bad download and the install. This test holds the rules of the component
update:

- the bundle record must list every file with a size and a SHA-256, and a file that
  is missing or whose bytes changed stops the update before anything is copied;
- a bundle file must sit under its own component's folder, with the folder
  canonicalised through one map (models/ and model are the same component);
- a component never goes backwards;
- every replaced file is kept under old/<version>/<component>/;
- the install manifest is rewritten for that component only, so Repair still trusts
  the install afterwards;
- files of the component the bundle does not carry are reported, never deleted.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import component_update, install_manifest, installer

RECORD = component_update.RECORD_NAME


class ComponentBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        (self.payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8", newline="\n")
        (self.payload / "models").mkdir()
        (self.payload / "models" / "level-a.gguf").write_bytes(b"\x00" * 64)
        self.target = self.base / "installed"
        # The model files in the payload need an explicit agreement before an install.
        accepted = {install_manifest.file_digest(path)
                    for path in (self.payload / "models").rglob("*") if path.is_file()}
        installer.install(self.payload, self.target, version="1.0", acceptance=accepted)
        self.bundle = self.base / "bundle"
        self.write_bundle("models/level-a.gguf", b"\x01" * 96, version="2.0", component="model")

    def write_bundle(self, relative, data, *, version="2.0", component="model", extra=None):
        path = self.bundle / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        files = [{"path": relative, "size": len(data),
                  "sha256": install_manifest.file_digest(path)}]
        files.extend(extra or [])
        (self.bundle / RECORD).write_text(json.dumps({
            "name": "level-a", "component": component, "version": version, "files": files,
        }, indent=2), encoding="utf-8")
        return path

    def test_a_good_bundle_verifies(self):
        check = component_update.verify_bundle(self.bundle)
        self.assertTrue(check["ok"], check)
        self.assertEqual(check["component"], "model")
        self.assertEqual(check["version"], "2.0")

    def test_a_missing_file_stops_the_bundle(self):
        (self.bundle / "models" / "level-a.gguf").unlink()
        check = component_update.verify_bundle(self.bundle)
        self.assertFalse(check["ok"])
        self.assertEqual(check["missing"], ["models/level-a.gguf"])

    def test_changed_bytes_stop_the_bundle(self):
        (self.bundle / "models" / "level-a.gguf").write_bytes(b"\x02" * 96)
        check = component_update.verify_bundle(self.bundle)
        self.assertFalse(check["ok"])
        self.assertEqual(check["changed"], ["models/level-a.gguf"])

    def test_a_bundle_file_outside_its_own_component_is_refused(self):
        self.write_bundle("app/main.py", b"print('hijack')\n", component="model")
        with self.assertRaises(component_update.ComponentError) as raised:
            component_update.read_bundle(self.bundle)
        self.assertIn("not part of the model component", str(raised.exception))


class ComponentUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        (self.payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8", newline="\n")
        (self.payload / "models").mkdir()
        (self.payload / "models" / "level-a.gguf").write_bytes(b"\x00" * 64)
        (self.payload / "models" / "level-b.gguf").write_bytes(b"\x00" * 32)
        self.target = self.base / "installed"
        # The model files in the payload need an explicit agreement before an install.
        accepted = {install_manifest.file_digest(path)
                    for path in (self.payload / "models").rglob("*") if path.is_file()}
        installer.install(self.payload, self.target, version="1.0", acceptance=accepted)
        self.bundle = self.base / "bundle"
        self.write_bundle([("models/level-a.gguf", b"\x01" * 96)], version="2.0")

    def write_bundle(self, files, *, version="2.0", component="model"):
        entries = []
        for relative, data in files:
            path = self.bundle / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            entries.append({"path": relative, "size": len(data),
                            "sha256": install_manifest.file_digest(path)})
        (self.bundle / RECORD).write_text(json.dumps({
            "name": "level-a", "component": component, "version": version, "files": entries,
        }, indent=2), encoding="utf-8")

    def test_the_plan_says_what_changes_and_what_the_bundle_does_not_carry(self):
        plan = component_update.plan(self.target, self.bundle)
        self.assertEqual(plan["component"], "model")
        self.assertEqual(plan["from_version"], "1.0")
        self.assertEqual(plan["to_version"], "2.0")
        self.assertEqual(plan["replaced"], ["models/level-a.gguf"])
        self.assertEqual(plan["added"], [])
        self.assertEqual(plan["absent"], ["models/level-b.gguf"])

    def test_an_update_replaces_the_file_keeps_the_old_one_and_updates_the_manifest(self):
        result = component_update.apply(component_update.plan(self.target, self.bundle), self.bundle)
        self.assertEqual(result["files_written"], 1)
        self.assertEqual(result["kept"], ["models/level-a.gguf"])
        self.assertEqual((self.target / "models" / "level-a.gguf").read_bytes(), b"\x01" * 96)
        kept = self.target / "old" / "1.0" / "model" / "models" / "level-a.gguf"
        self.assertEqual(kept.read_bytes(), b"\x00" * 64)
        # Repair still trusts the install: every manifest hash matches the disk.
        manifest = install_manifest.read(self.target / install_manifest.MANIFEST_NAME)
        check = install_manifest.verify(self.target, manifest)
        self.assertEqual(check["counts"][install_manifest.MISSING], 0)
        self.assertEqual(check["counts"][install_manifest.CORRUPT], 0)
        self.assertEqual(component_update.journal_state(self.target), "finished")

    def test_the_file_the_bundle_does_not_carry_is_still_there(self):
        component_update.apply(component_update.plan(self.target, self.bundle), self.bundle)
        self.assertTrue((self.target / "models" / "level-b.gguf").is_file())

    def test_an_older_bundle_is_refused(self):
        self.write_bundle([("models/level-a.gguf", b"\x01" * 96)], version="0.9")
        with self.assertRaises(component_update.ComponentError) as raised:
            component_update.plan(self.target, self.bundle)
        self.assertIn("cannot take it back", str(raised.exception))
        self.assertEqual((self.target / "models" / "level-a.gguf").read_bytes(), b"\x00" * 64)

    def test_a_bundle_that_does_not_verify_never_reaches_the_install(self):
        (self.bundle / "models" / "level-a.gguf").write_bytes(b"\x03" * 96)
        with self.assertRaises(component_update.ComponentError) as raised:
            component_update.plan(self.target, self.bundle)
        self.assertIn("Nothing was touched", str(raised.exception))
        self.assertEqual((self.target / "models" / "level-a.gguf").read_bytes(), b"\x00" * 64)

    def test_a_new_file_is_added_and_recorded(self):
        self.write_bundle([("models/level-a.gguf", b"\x01" * 96),
                           ("models/level-c.gguf", b"\x04" * 48)], version="2.0")
        plan = component_update.plan(self.target, self.bundle)
        self.assertEqual(plan["added"], ["models/level-c.gguf"])
        component_update.apply(plan, self.bundle)
        self.assertTrue((self.target / "models" / "level-c.gguf").is_file())
        manifest = install_manifest.read(self.target / install_manifest.MANIFEST_NAME)
        paths = {entry["path"] for entry in manifest["files"]}
        self.assertIn("models/level-c.gguf", paths)


class ComponentCommandTests(unittest.TestCase):
    """The command line says what it did, and its exit code says how it went."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        payload = self.base / "payload"
        (payload / "app").mkdir(parents=True)
        (payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8", newline="\n")
        (payload / "models").mkdir()
        model = payload / "models" / "level-a.gguf"
        model.write_bytes(b"\x00" * 64)
        self.target = self.base / "installed"
        installer.install(payload, self.target, version="1.0",
                          acceptance={install_manifest.file_digest(model)})
        self.bundle = self.base / "bundle"
        path = self.bundle / "models" / "level-a.gguf"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"\x01" * 96)
        (self.bundle / RECORD).write_text(json.dumps({
            "name": "level-a", "component": "model", "version": "2.0",
            "files": [{"path": "models/level-a.gguf", "size": 96,
                       "sha256": install_manifest.file_digest(path)}],
        }, indent=2), encoding="utf-8")
        from alpha import update_component
        self.command = update_component

    def run_main(self, *arguments):
        return self.command.main(list(arguments))

    def test_a_check_changes_nothing_and_exits_zero(self):
        self.assertEqual(self.run_main("--target", str(self.target), "--bundle", str(self.bundle)), 0)
        self.assertEqual((self.target / "models" / "level-a.gguf").read_bytes(), b"\x00" * 64)

    def test_apply_writes_the_file_and_exits_zero(self):
        self.assertEqual(self.run_main("--target", str(self.target), "--bundle", str(self.bundle),
                                       "--apply"), 0)
        self.assertEqual((self.target / "models" / "level-a.gguf").read_bytes(), b"\x01" * 96)

    def test_a_bundle_that_does_not_verify_exits_three(self):
        (self.bundle / "models" / "level-a.gguf").write_bytes(b"\x09" * 96)
        self.assertEqual(self.run_main("--target", str(self.target), "--bundle", str(self.bundle)), 3)
        self.assertEqual((self.target / "models" / "level-a.gguf").read_bytes(), b"\x00" * 64)


if __name__ == "__main__":
    unittest.main()
