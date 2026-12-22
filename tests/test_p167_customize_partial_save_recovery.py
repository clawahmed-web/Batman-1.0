import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CustomizePartialSaveRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        start = source.index("    def _apply_name_update(")
        end = source.index("    def _centre_overlay(", start)
        cls.method = source[start:end]

    def test_voice_persistence_failure_keeps_customize_open_until_aggregate_warning(self):
        method = self.method
        voice_block = method[method.index("        if voice:"):method.index("        config_saved = False")]
        self.assertIn("except Exception as exc:", voice_block)
        self.assertIn('save_failures.append(f"Voice: {exc}")', voice_block)
        self.assertIn("overlay._save_error = True", voice_block)
        self.assertNotIn("QMessageBox.warning(", voice_block)
        config_attempt = method.index("update_config(**fields)")
        warning = method.index('self, "Some changes not saved"')
        self.assertLess(config_attempt, warning)
        self.assertEqual(method.count("QMessageBox.warning("), 2)

    def test_user_name_or_accent_persistence_failure_keeps_customize_open(self):
        method = self.method
        start = method.index('except Exception as e:', method.index("update_config(**fields)"))
        end = method.index("        self._refresh_identity_rows()", start)
        handler = method[start:end]
        self.assertIn('overlay = getattr(self, "_customize_overlay", None)', handler)
        self.assertIn("overlay._save_error = True", handler)
        self.assertIn('"Some changes not saved"', handler)
        self.assertIn("QMessageBox.warning(", handler)
        self.assertLess(handler.index("overlay._save_error = True"), handler.index("QMessageBox.warning("))

    def test_success_messages_are_only_emitted_after_config_persistence(self):
        method = self.method
        update_at = method.index("update_config(**fields)")
        success_at = method.index('self._log.append_log(f"SYS: Profile unchanged — {display}")')
        self.assertLess(update_at, success_at)

    def test_profile_validation_recovery_remains_present(self):
        method = self.method
        self.assertIn('QMessageBox.warning(self, "Assistant profile not saved", str(exc))', method)
        self.assertIn("overlay._save_error = True", method)


if __name__ == "__main__":
    unittest.main()
