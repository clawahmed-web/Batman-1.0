"""Installer patch 1: the manifest is written, read, verified, and cannot be fooled."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from core import install_manifest as manifest_module


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "app").mkdir()
        (self.root / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8", newline="\n")
        (self.root / "model").mkdir()
        (self.root / "model" / "level-a.gguf").write_bytes(b"\x00" * 4096)
        (self.root / "readme.txt").write_text("hello\n", encoding="utf-8")

    def build(self, **kwargs):
        return manifest_module.build(self.root, **kwargs)

    def test_build_records_every_file_with_size_and_hash(self):
        manifest = self.build()
        paths = [item["path"] for item in manifest["files"]]
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(set(paths), {"app/main.py", "model/level-a.gguf", "readme.txt"})
        entry = next(item for item in manifest["files"] if item["path"] == "app/main.py")
        self.assertEqual(entry["size"], len("print('batman')\n"))
        self.assertEqual(entry["sha256"], manifest_module.file_digest(self.root / "app" / "main.py"))

    def test_components_are_taken_from_the_top_folder(self):
        manifest = self.build()
        by_path = {item["path"]: item["component"] for item in manifest["files"]}
        self.assertEqual(by_path["app/main.py"], "app")
        self.assertEqual(by_path["model/level-a.gguf"], "model")
        self.assertEqual(by_path["readme.txt"], "app")

    def test_build_can_record_only_the_payload_it_laid_down(self):
        manifest = self.build(entries=["app/main.py"])
        self.assertEqual([item["path"] for item in manifest["files"]], ["app/main.py"])

    def test_write_and_read_round_trip(self):
        manifest = self.build(version="1.0")
        path = manifest_module.write(self.root / manifest_module.MANIFEST_NAME, manifest)
        again = manifest_module.read(path)
        self.assertEqual(again["files"], manifest["files"])
        self.assertEqual(again["digest"], manifest["digest"])

    def test_write_is_atomic_and_leaves_no_temporary_file(self):
        manifest_module.write(self.root / manifest_module.MANIFEST_NAME, self.build())
        leftovers = [p.name for p in self.root.iterdir() if p.name.endswith(".tmp")]
        self.assertEqual(leftovers, [])

    def test_the_digest_changes_when_a_recorded_hash_changes(self):
        manifest = self.build()
        before = manifest["digest"]
        manifest["files"][0]["sha256"] = "0" * 64
        self.assertNotEqual(manifest_module.digest(manifest), before)

    def test_a_hand_edited_manifest_is_refused(self):
        manifest = self.build()
        path = manifest_module.write(self.root / manifest_module.MANIFEST_NAME, manifest)
        body = json.loads(path.read_text(encoding="utf-8"))
        body["files"][0]["sha256"] = "f" * 64
        path.write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaises(manifest_module.ManifestError):
            manifest_module.read(path)

    def test_a_missing_manifest_is_an_error_not_an_empty_list(self):
        with self.assertRaises(manifest_module.ManifestError):
            manifest_module.read(self.root / "nothing-here.json")

    def test_a_manifest_from_another_version_is_refused(self):
        path = self.root / manifest_module.MANIFEST_NAME
        path.write_text(json.dumps({"version": 99, "files": []}), encoding="utf-8")
        with self.assertRaises(manifest_module.ManifestError):
            manifest_module.read(path)

    def test_absolute_and_parent_paths_are_refused(self):
        for bad in ("/etc/passwd", "C:/Windows/system32/x.dll", "../outside.txt", "app/../../x"):
            with self.subTest(bad=bad):
                with self.assertRaises(manifest_module.ManifestError):
                    manifest_module.build(self.root, entries=[bad])

    def test_a_symlink_that_points_outside_the_root_is_called_corrupt_not_ok(self):
        outside = tempfile.NamedTemporaryFile(delete=False)
        outside.write(b"secret")
        outside.close()
        self.addCleanup(os.unlink, outside.name)
        link = self.root / "app" / "link.py"
        try:
            os.symlink(outside.name, link)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are not available here")
        manifest = {"version": 1, "files": [{
            "path": "app/link.py", "size": 6,
            "sha256": manifest_module.file_digest(Path(outside.name)),
            "version": "1.0", "component": "app",
        }]}
        report = manifest_module.verify(self.root, manifest)
        # An escape is reported as corrupt with a reason, not as a missing file:
        # the file is there, but it is not the file the installer put down.
        self.assertEqual(report["entries"][0]["state"], manifest_module.CORRUPT)
        self.assertIn("escapes", report["entries"][0]["reason"])

    def test_verify_calls_out_missing_corrupt_and_good_files(self):
        manifest = self.build()
        (self.root / "readme.txt").unlink()
        (self.root / "model" / "level-a.gguf").write_bytes(b"\x01" * 4096)
        report = manifest_module.verify(self.root, manifest)
        states = {entry["path"]: entry["state"] for entry in report["entries"]}
        self.assertEqual(states["readme.txt"], manifest_module.MISSING)
        self.assertEqual(states["model/level-a.gguf"], manifest_module.CORRUPT)
        self.assertEqual(states["app/main.py"], manifest_module.OK)
        self.assertEqual(report["counts"], {"ok": 1, "missing": 1, "corrupt": 1, "version-different": 0})

    def test_verify_reports_a_different_version_instead_of_upgrading_silently(self):
        manifest = self.build(version="1.0")
        report = manifest_module.verify(self.root, manifest, version="2.0")
        self.assertTrue(all(entry["state"] == manifest_module.VERSION_DIFFERENT for entry in report["entries"]))
        self.assertEqual(report["counts"][manifest_module.VERSION_DIFFERENT], 3)

    def test_unowned_files_are_reported_and_never_claimed(self):
        manifest = self.build()
        (self.root / "notes-from-the-user.txt").write_text("mine\n", encoding="utf-8")
        found = manifest_module.unowned(self.root, manifest)
        self.assertEqual(found, ["notes-from-the-user.txt"])
        self.assertNotIn("notes-from-the-user.txt", manifest_module.verify(self.root, manifest)["owned"])

    def test_unicode_file_names_survive_a_round_trip(self):
        (self.root / "قصة.txt").write_text("مرحبا\n", encoding="utf-8")
        path = manifest_module.write(self.root / manifest_module.MANIFEST_NAME, self.build())
        again = manifest_module.read(path)
        self.assertIn("قصة.txt", [item["path"] for item in again["files"]])


if __name__ == "__main__":
    unittest.main()
