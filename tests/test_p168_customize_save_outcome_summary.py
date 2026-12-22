"""P168 contracts for a single, truthful Customize partial-save outcome."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CustomizeSaveOutcomeSummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        start = source.index("    def _apply_name_update(")
        end = source.index("    def _centre_overlay(", start)
        cls.method = source[start:end]

    def test_voice_and_config_failures_are_accumulated(self):
        method = self.method
        self.assertIn("save_failures = []", method)
        profile_start = method.index("edit_profile(")
        profile_handler = method.index("except Exception as exc:", profile_start)
        self.assertGreater(profile_handler, profile_start)
        self.assertIn("voice_failed = False", method)
        self.assertIn("voice_failed = True", method)
        self.assertIn('save_failures.append(f"Voice: {exc}")', method)
        voice_block_start = method.index("        if voice:", profile_handler)
        voice_start = method.index('save_failures.append(f"Voice: {exc}")', voice_block_start)
        self.assertIn("except Exception as exc:", method[voice_block_start:voice_start])
        self.assertIn('save_failures.append(f"User name / UI colour: {e}")', method)
        self.assertIn("if ui_color and not voice_failed:", method)
        self.assertIn("UI colour deferred until voice save succeeds", method)
        self.assertGreaterEqual(method.count("overlay._save_error = True"), 3)

    def test_one_warning_is_shown_after_both_persistence_attempts(self):
        method = self.method
        self.assertEqual(method.count("QMessageBox.warning("), 2)  # profile rejection + partial outcome
        voice = method.index("save_failures.append(f\"Voice: {exc}\")")
        config = method.index("save_failures.append(f\"User name / UI colour: {e}\")")
        warning = method.index('self, "Some changes not saved"')
        self.assertLess(voice, warning)
        self.assertLess(config, warning)
        self.assertIn('"; ".join(reported_items)', method)
        self.assertIn('"ERR: Customize partially saved — "', method)

    def test_success_logs_are_not_emitted_for_a_partial_save(self):
        method = self.method
        outcome = method.index("        if save_failures or deferred_settings:")
        success = method.index("        else:\n            if profile_changed:", outcome)
        self.assertLess(outcome, success)
        self.assertIn("if color_changed and config_saved:", method)
        self.assertIn("if voice_changed:", method)

    def test_failed_save_keeps_form_open_and_voice_retry_remains_possible(self):
        method = self.method
        self.assertIn("overlay._save_error = True", method)
        self.assertIn("if voice_changed and self.on_voice_change:", method)
        self.assertIn("self.on_voice_change()", method)


if __name__ == "__main__":
    unittest.main()
