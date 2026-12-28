import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ProfileEditApplyRestartUiTests(unittest.TestCase):
    def test_apply_button_tracks_full_profile_difference_at_startup(self):
        source = (ROOT / "app/gui/window.py").read_text(encoding="utf-8")
        self.assertIn("profile_pending = self._profile_restart_pending()", source)
        self.assertIn("self._profile_apply_btn.setVisible(profile_pending)", source)
        self.assertNotIn("selected != runtime_profile().id", source)

    def test_profile_selection_and_editor_refresh_the_same_pending_state(self):
        source = (ROOT / "app/gui/window.py").read_text(encoding="utf-8")
        start = source.index("    def _profile_restart_pending(")
        end = source.index("    def _request_profile_restart(", start)
        methods = source[start:end]
        self.assertIn("return profile_restart_pending()", methods)
        self.assertIn("pending = self._profile_restart_pending()", methods)
        select_start = source.index("    def _select_next_profile(")
        select_end = source.index("    def _request_profile_restart(", select_start)
        self.assertIn("self._refresh_profile_restart_state()", source[select_start:select_end])
        editor_start = source.index("    def _apply_name_update(")
        editor_end = source.index("    def _centre_overlay(", editor_start)
        self.assertIn("self._refresh_profile_restart_state()", source[editor_start:editor_end])

    def test_apply_guard_compares_persisted_profile_not_only_profile_id(self):
        source = (ROOT / "app/gui/window.py").read_text(encoding="utf-8")
        start = source.index("    def _request_profile_restart(")
        end = source.index("    def _open_create_profile(", start)
        self.assertIn("if not self._profile_restart_pending():", source[start:end])


if __name__ == "__main__":
    unittest.main()
