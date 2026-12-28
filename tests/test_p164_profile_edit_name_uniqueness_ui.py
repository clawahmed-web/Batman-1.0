import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ProfileEditNameUniquenessUiTests(unittest.TestCase):
    def test_duplicate_profile_edit_is_reported_in_a_modal_warning(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        start = source.index("    def _apply_name_update(")
        end = source.index("    def _centre_overlay(", start)
        method = source[start:end]
        self.assertIn('self._log.append_log(f"ERR: Profile save failed — {exc}")', method)
        self.assertIn('QMessageBox.warning(self, "Assistant profile not saved", str(exc))', method)
        self.assertLess(method.index("QMessageBox.warning"), method.index("return"))


if __name__ == "__main__":
    unittest.main()
