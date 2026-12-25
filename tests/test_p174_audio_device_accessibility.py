# Revalidate this exact PR head after the P173 mainline merge and status refresh.
"""P174: audio device controls expose accessible names and useful status descriptions."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
AUDIO = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "AudioDeviceOverlay"
)


def method(name):
    return next(
        node for node in AUDIO.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
    )


class AudioDeviceAccessibilityTests(unittest.TestCase):
    def test_panel_and_primary_actions_are_named_on_the_audio_overlay(self):
        audio = next(
            node for node in TREE.body
            if isinstance(node, ast.ClassDef) and node.name == "AudioDeviceOverlay"
        )
        plugin = next(
            node for node in TREE.body
            if isinstance(node, ast.ClassDef) and node.name == "PluginManagerOverlay"
        )
        audio_source = ast.unparse(audio)
        plugin_source = ast.unparse(plugin)
        self.assertIn("Audio device settings", audio_source)
        self.assertIn("setAccessibleName", audio_source)
        self.assertNotIn("Audio device settings", plugin_source)
        for value in (
            "Apply audio device settings", "Close audio device settings", "Audio devices",
        ):
            with self.subTest(value=value):
                self.assertIn(value, audio_source)

    def test_device_rows_name_selectors_tests_meters_and_results_by_direction(self):
        init = method("__init__")
        nested_row = next(
            node for node in ast.walk(init)
            if isinstance(node, ast.FunctionDef) and node.name == "_row"
        )
        source = ast.unparse(nested_row)
        for value in (
            "Microphone device", "Speaker device",
            "Test microphone input", "Test speaker output",
            "Microphone input level", "Speaker test progress",
            "Microphone test result", "Speaker test result",
        ):
            with self.subTest(value=value):
                self.assertIn(value, source)
        self.assertIn("setAccessibleDescription", source)

    def test_routing_status_and_refresh_are_exposed(self):
        for value in (
            "Microphone routing status", "Speaker routing status",
            "Audio runtime health", "Refresh audio routing status",
        ):
            with self.subTest(value=value):
                self.assertIn(value, SOURCE)
        self.assertIn("configured and active microphone endpoint", SOURCE)
        self.assertIn("recent microphone and speaker stream activity", SOURCE)

    def test_optional_volume_control_has_accessible_value_context(self):
        self.assertIn("Speaker output volume", SOURCE)
        self.assertIn("Speaker output volume value", SOURCE)
        self.assertIn("Adjust the volume of the selected speaker device", SOURCE)

    def test_live_test_feedback_is_not_misrepresented_as_physical_acceptance(self):
        self.assertIn("Reports the outcome of the live device test", SOURCE)
        self.assertIn("Shows the live microphone signal level during the input test", SOURCE)
        self.assertIn("Save the selected microphone and speaker devices", SOURCE)


if __name__ == "__main__":
    unittest.main()
