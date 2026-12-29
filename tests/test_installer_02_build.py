"""Installer patch 2: the payload, the plan and the spec are deterministic."""
import json
import tempfile
import unittest
from pathlib import Path

from alpha import build_installer


class BuildPlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "app").mkdir()
        (self.root / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8")
        (self.root / "app" / "gui").mkdir()
        (self.root / "app" / "gui" / "window.py").write_text("x = 1\n", encoding="utf-8")
        (self.root / "assets").mkdir()
        (self.root / "assets" / "icon.png").write_bytes(b"\x89PNG")
        (self.root / "models").mkdir()
        (self.root / "models" / "level-a.gguf").write_bytes(b"\x00" * 1024)

    def test_payload_lists_every_component_file_sorted(self):
        files = build_installer.payload(self.root)
        self.assertEqual([item["path"] for item in files],
                         ["app/gui/window.py", "app/main.py", "assets/icon.png", "models/level-a.gguf"])
        self.assertEqual([item["component"] for item in files], ["app", "app", "assets", "models"])

    def test_a_tree_without_the_entry_script_is_refused(self):
        (self.root / "app" / "main.py").unlink()
        with self.assertRaises(build_installer.BuildError):
            build_installer.payload(self.root)

    def test_compiled_python_is_not_payload(self):
        """A tree that has been run in must give the same payload as a fresh one."""
        cache = self.root / "app" / "__pycache__"
        cache.mkdir()
        (cache / "main.cpython-312.pyc").write_bytes(b"\x00" * 16)
        (self.root / "app" / "stray.pyc").write_bytes(b"\x00" * 8)
        files = build_installer.payload(self.root)
        self.assertEqual([item["path"] for item in files],
                         ["app/gui/window.py", "app/main.py", "assets/icon.png", "models/level-a.gguf"])

    def test_the_plan_does_not_change_when_a_cache_appears(self):
        before = build_installer.plan(self.root, version="1.0")
        cache = self.root / "app" / "__pycache__"
        cache.mkdir()
        (cache / "main.cpython-312.pyc").write_bytes(b"\x00" * 16)
        after = build_installer.plan(self.root, version="1.0")
        self.assertEqual(before["digest"], after["digest"])

    def test_an_empty_payload_is_refused(self):
        empty = Path(self.temp.name) / "empty"
        (empty / "app").mkdir(parents=True)
        (empty / "app" / "main.py").write_text("pass\n", encoding="utf-8")
        with self.assertRaises(build_installer.BuildError):
            build_installer.payload(empty, components=("models",))

    def test_two_runs_produce_the_same_plan_bytes(self):
        first = build_installer.plan(self.root, version="1.0")
        second = build_installer.plan(self.root, version="1.0")
        self.assertEqual(first, second)
        self.assertEqual(build_installer.plan_digest(first), build_installer.plan_digest(second))

    def test_the_timestamp_does_not_drift_between_runs(self):
        first = build_installer.plan(self.root, version="1.0")
        second = build_installer.plan(self.root, version="1.0")
        self.assertEqual(first["source_date_epoch"], build_installer.DEFAULT_EPOCH)
        self.assertEqual(first["source_date_epoch"], second["source_date_epoch"])

    def test_a_different_version_changes_the_plan_digest(self):
        one = build_installer.plan(self.root, version="1.0")
        two = build_installer.plan(self.root, version="2.0")
        self.assertNotEqual(one["digest"], two["digest"])

    def test_a_changed_file_changes_the_plan_digest(self):
        before = build_installer.plan(self.root, version="1.0")["digest"]
        (self.root / "assets" / "icon.png").write_bytes(b"\x89PNG\r\n")
        after = build_installer.plan(self.root, version="1.0")["digest"]
        self.assertNotEqual(before, after)

    def test_the_total_size_matches_the_files(self):
        body = build_installer.plan(self.root, version="1.0")
        self.assertEqual(body["total_bytes"], sum(item["size"] for item in body["files"]))

    def test_the_spec_is_a_onefile_build_that_carries_every_payload_file(self):
        body = build_installer.plan(self.root, version="1.0")
        text = build_installer.spec_text(body)
        self.assertIn("onefile=True", text)
        self.assertIn("console=False", text)
        self.assertIn("'app/main.py'", text)
        self.assertIn(body["digest"], text)
        for item in body["files"]:
            self.assertIn(item["path"], text)

    def test_the_spec_names_no_path_with_a_backslash(self):
        """A backslash in the spec is an escape sequence, and broke the build on Windows."""
        body = build_installer.plan(self.root, version="1.0")
        text = build_installer.spec_text(body)
        self.assertNotIn("\\", text)
        compile(text, "batman.spec", "exec")

    def test_the_spec_finds_the_tree_from_where_it_was_written(self):
        """The build writes the spec to build/, and the payload lives one level up."""
        body = build_installer.plan(self.root, version="1.0")
        text = build_installer.spec_text(body)
        self.assertIn("ROOT = os.path.dirname(os.path.abspath(SPECPATH))", text)
        self.assertIn("_src('app/main.py')", text)
        self.assertIn("pathex=[_src('app')]", text)
        self.assertNotIn("    ['app/main.py'],", text)

    def test_writing_the_plan_twice_gives_identical_files(self):
        body = build_installer.plan(self.root, version="1.0")
        one = build_installer.write_plan(self.root / "plan-1.json", body)
        two = build_installer.write_plan(self.root / "plan-2.json", body)
        self.assertEqual(one.read_text(encoding="utf-8"), two.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(one.read_text(encoding="utf-8"))["digest"], body["digest"])

    def test_the_command_line_writes_plan_and_spec(self):
        plan_path = self.root / "out" / "plan.json"
        spec_path = self.root / "out" / "batman.spec"
        code = build_installer.main([
            "--source", str(self.root), "--version", "1.0",
            "--plan", str(plan_path), "--spec", str(spec_path),
        ])
        self.assertEqual(code, 0)
        self.assertTrue(plan_path.is_file())
        self.assertTrue(spec_path.is_file())
        self.assertIn("onefile=True", spec_path.read_text(encoding="utf-8"))

    def test_the_command_line_refuses_a_tree_with_no_payload(self):
        empty = Path(self.temp.name) / "nothing"
        empty.mkdir()
        self.assertEqual(build_installer.main(["--source", str(empty), "--version", "1.0"]), 2)


if __name__ == "__main__":
    unittest.main()
