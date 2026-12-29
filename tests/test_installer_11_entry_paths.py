"""Installer patch 9b: every entry script runs from the repository root.

The build job on Windows failed with ``ModuleNotFoundError: No module named
'core'``: run as ``python alpha/build_installer.py``, Python puts ``alpha/`` on
the path, not the repository root, so ``from core import ...`` could not be
found. The tests never caught it because they run with ``app/`` as the working
directory. Each script in ``alpha/`` now puts ``app/`` on the path itself, and
this test runs the scripts the way the build job does: as a subprocess from the
repository root, with ``PYTHONPATH`` cleared.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from alpha import build_installer, repair_install, repair_mode

ROOT = Path(__file__).resolve().parent.parent
ENTRY_SCRIPTS = ("alpha/build_installer.py", "alpha/repair_install.py", "alpha/repair_mode.py")


class EntryPathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)

    def environment(self):
        """The environment of the build job: no PYTHONPATH, an empty home."""
        env = {key: value for key, value in os.environ.items()
               if key not in ("PYTHONPATH", "PYTHONHOME")}
        home = self.base / "home"
        home.mkdir(exist_ok=True)
        env.update({
            "HOME": str(home),
            "USERPROFILE": str(home),
            "APPDATA": str(home / "appdata"),
            "LOCALAPPDATA": str(home / "localappdata"),
            "PYTHONUTF8": "1",
            "QT_QPA_PLATFORM": "offscreen",
        })
        return env

    def run_script(self, script, *arguments):
        return subprocess.run(
            [sys.executable, str(ROOT / script), *arguments],
            cwd=str(ROOT), env=self.environment(),
            capture_output=True, text=True, timeout=300,
        )

    def assert_no_import_failure(self, done, script):
        self.assertNotIn("ModuleNotFoundError", done.stderr, f"{script}: {done.stderr}")
        self.assertNotIn("No module named 'core'", done.stderr, f"{script}: {done.stderr}")

    def test_the_build_plan_is_written_from_the_repository_root(self):
        """The exact command the build job runs, on a tree small enough to hash."""
        source = self.base / "source"
        (source / "app" / "gui").mkdir(parents=True)
        (source / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8")
        (source / "app" / "gui" / "window.py").write_text("x = 1\n", encoding="utf-8")
        plan = self.base / "out" / "plan.json"
        spec = self.base / "out" / "batman.spec"
        done = self.run_script(
            "alpha/build_installer.py", "--source", str(source), "--version", "ci",
            "--plan", str(plan), "--spec", str(spec), "--summary",
        )
        self.assert_no_import_failure(done, "alpha/build_installer.py")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(plan.is_file())
        self.assertTrue(spec.is_file())
        body = build_installer.read_plan(plan) if hasattr(build_installer, "read_plan") else None
        if body is not None:
            self.assertEqual([item["path"] for item in body["files"]],
                             ["app/gui/window.py", "app/main.py"])

    def test_every_entry_script_starts_from_the_repository_root(self):
        for script in ENTRY_SCRIPTS:
            with self.subTest(script=script):
                # --help for the two that parse arguments; repair_mode has none,
                # so it is started against an empty home and only has to import.
                arguments = ("--help",) if script != "alpha/repair_mode.py" else ("--json",)
                done = self.run_script(script, *arguments)
                self.assert_no_import_failure(done, script)

    def test_the_app_folder_is_on_the_path_after_import(self):
        wanted = str((ROOT / "app").resolve())
        found = {str(Path(entry).resolve()) for entry in sys.path if entry}
        self.assertIn(wanted, found)
        for module in (build_installer, repair_install, repair_mode):
            self.assertEqual(str(module._APP_DIR.resolve()), wanted)


if __name__ == "__main__":
    unittest.main()
