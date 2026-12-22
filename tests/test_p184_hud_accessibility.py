"""P184: the central assistant HUD exposes state without announcing animation frames."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "hud.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
HUD = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "HudCanvas"
)


def method(name):
    return next(
        node for node in HUD.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class HudAccessibilityTests(unittest.TestCase):
    def test_visualizer_has_stable_accessible_name_and_initial_description(self):
        init = ast.unparse(method("__init__"))
        self.assertIn("setAccessibleName('Assistant status visualizer')", init)
        self.assertIn("_refresh_accessible_status()", init)

    def test_status_description_covers_assistant_mode_state_mute_and_speech(self):
        refresh = ast.unparse(method("_refresh_accessible_status"))
        for field in (
            "self._assistant_name", "self.hud_style", "self.state",
            "self.muted", "self.speaking",
        ):
            with self.subTest(field=field):
                self.assertIn(field, refresh)
        self.assertIn("setAccessibleDescription", refresh)
        self.assertIn("if description != self._accessible_status_cache", refresh)

    def test_status_refresh_is_polled_without_changing_animation_or_audio_flow(self):
        step = ast.unparse(method("_step"))
        self.assertIn("_refresh_accessible_status", step)
        self.assertIn("self._avatar.step", step)
        self.assertIn("self._amp_disp", SOURCE)
        self.assertTrue(any(node.name == "push_visemes" for node in HUD.body if isinstance(node, ast.FunctionDef)))

    def test_refresh_is_transition_based_not_frame_rate_text_churn(self):
        refresh = ast.unparse(method("_refresh_accessible_status"))
        self.assertIn("self._accessible_status_cache = description", refresh)
        self.assertNotIn("time.time()", refresh)
        self.assertNotIn("self._amp_disp", refresh)


if __name__ == "__main__":
    unittest.main()
