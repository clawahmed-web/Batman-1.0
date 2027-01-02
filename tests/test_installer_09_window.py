"""Installer patch 8: the window shows what will happen and cannot install unasked."""
import tempfile
import unittest
from pathlib import Path

from core import installer_consent as consent

try:
    from PyQt6.QtWidgets import QApplication
except Exception:  # pragma: no cover - Qt is not installed here
    QApplication = None


@unittest.skipIf(QApplication is None, "PyQt6 is not installed")
class InstallerWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        (self.payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8", newline="\n")
        self.target = self.base / "installed"
        from gui import installer_window
        self.window_module = installer_window

    def make(self, **kwargs):
        return self.window_module.InstallerWindow(self.payload, self.target, **kwargs)

    def test_the_window_lists_the_payload_and_the_target(self):
        window = self.make()
        self.assertIn("app/main.py", window._contents.toPlainText())
        self.assertIn(str(self.target), window._target_label.text())

    def test_an_install_with_no_models_is_ready_at_once(self):
        window = self.make()
        self.assertTrue(window.ready())
        self.assertTrue(window._install_button.isEnabled())

    def test_a_payload_with_a_model_is_not_ready_until_it_is_agreed_to(self):
        (self.payload / "models").mkdir()
        (self.payload / "models" / "level-a.gguf").write_bytes(b"\x00" * 1024)
        window = self.make()
        self.assertFalse(window.ready())
        self.assertFalse(window._install_button.isEnabled())
        box = list(window._agreements.values())[0]
        self.assertIn("level-a.gguf", box.text())
        box.setChecked(True)
        window.refresh()
        self.assertTrue(window.ready())

    def test_installing_writes_the_files_and_says_so(self):
        window = self.make()
        result = window.install()
        self.assertTrue(result["ok"])
        self.assertTrue((self.target / "app" / "main.py").is_file())
        self.assertIn("Installed 1 file(s)", window._status.text())
        self.assertIn("Installed into", window.summary())

    def test_a_model_that_was_not_agreed_to_stops_the_install_and_says_why(self):
        (self.payload / "models").mkdir()
        (self.payload / "models" / "level-a.gguf").write_bytes(b"\x00" * 1024)
        window = self.make()
        result = window.install()
        self.assertFalse(result["ok"])
        self.assertIn("level-a.gguf", window._status.text())
        self.assertFalse((self.target / "models" / "level-a.gguf").exists())

    def test_the_agreement_is_recorded_before_the_files_land(self):
        (self.payload / "models").mkdir()
        (self.payload / "models" / "level-a.gguf").write_bytes(b"\x00" * 1024)
        window = self.make()
        box = list(window._agreements.values())[0]
        box.setChecked(True)
        window.install()
        accepted = consent.accepted_hashes(self.target)
        self.assertEqual(len(accepted), 1)

    def test_repair_on_a_healthy_copy_reports_nothing_to_do(self):
        window = self.make()
        window.install()
        result = window.repair()
        self.assertTrue(result["ok"])
        self.assertEqual(result["restored"], [])

    def test_repair_puts_back_a_deleted_file(self):
        window = self.make()
        window.install()
        (self.target / "app" / "main.py").unlink()
        result = window.repair()
        self.assertEqual(result["restored"], ["app/main.py"])
        self.assertIn("Repaired 1 file(s)", window.summary())

    def test_a_missing_install_is_reported_not_crashed(self):
        window = self.make()
        result = window.repair()
        self.assertFalse(result["ok"])
        self.assertIn("Repair cannot run", window._status.text())

    def test_the_summary_before_any_action_says_nothing_was_done(self):
        self.assertEqual(self.make().summary(), "Nothing was done.")


if __name__ == "__main__":
    unittest.main()
