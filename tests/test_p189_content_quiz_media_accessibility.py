"""P189: content, quiz, media and runtime action panels are accessible."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
MAIN = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == "MainWindow")


def method(name):
    return next(node for node in MAIN.body if isinstance(node, ast.FunctionDef) and node.name == name)


class ContentQuizMediaAccessibilityTests(unittest.TestCase):
    def test_camera_and_video_controls_have_stable_accessible_names(self):
        for label in (
            "Live camera feed heading", "Close live camera feed",
            "Live camera preview", "Video playback heading", "Toggle video sound",
            "Close video playback",
        ):
            with self.subTest(label=label):
                self.assertIn(label, SOURCE)

    def test_tasks_routines_switch_announces_current_destination(self):
        self.assertIn('self._panel_switch.setAccessibleName("Switch between tasks and routines")', SOURCE)
        flip = ast.get_source_segment(SOURCE, method("_flip_tasks_panel"))
        self.assertIn("setAccessibleDescription", flip)
        self.assertIn("Show background tasks", flip)
        self.assertIn("Show scheduled routines", flip)

    def test_briefing_and_runtime_recovery_actions_are_named(self):
        for label in (
            "Briefing panel", "Dismiss briefing panel", "Briefing content",
            "Restart BATMAN after runtime cleanup", "Retry BATMAN shutdown",
        ):
            with self.subTest(label=label):
                self.assertIn(label, SOURCE)

    def test_quiz_progress_is_attached_to_real_panel_widget(self):
        build = ast.get_source_segment(SOURCE, method("_build_quiz_panel"))
        render = ast.get_source_segment(SOURCE, method("_quiz_render"))
        self.assertIn('w.setAccessibleName("Interactive quiz panel")', build)
        self.assertIn("self._quiz_panel.setAccessibleDescription", render)
        self.assertNotIn("self._quiz_count_lbl.setAccessibleName", render)
        self.assertIn('self._quiz_q_lbl.setAccessibleName("Current quiz question")', build)
        self.assertIn('self._quiz_answers.setAccessibleName("Quiz answer choices")', build)
        self.assertIn('self._quiz_note_lbl.setAccessibleName("Quiz feedback")', build)
        self.assertIn('self._quiz_next_btn.setAccessibleName("Next quiz question")', build)

    def test_dynamic_quiz_answer_controls_are_named(self):
        helper = ast.get_source_segment(SOURCE, method("_quiz_btn"))
        render = ast.get_source_segment(SOURCE, method("_quiz_render"))
        self.assertIn("b.setAccessibleName(text.strip())", helper)
        self.assertIn('field.setAccessibleName("Your quiz answer")', render)
        self.assertIn('send.setAccessibleName("Submit quiz answer")', render)

    def test_video_sound_accessibility_description_tracks_mute_state(self):
        sync = ast.get_source_segment(SOURCE, method("_sync_video_mute_btn"))
        self.assertIn("setAccessibleDescription", sync)
        self.assertIn("Video sound is muted", sync)
        self.assertIn("Video sound is on", sync)


if __name__ == "__main__":
    unittest.main()
