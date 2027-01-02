"""P176: Customize controls are named and HueWheel supports keyboard operation."""
import ast
from pathlib import Path
import unittest

try:
    from PyQt6.QtCore import QEvent, Qt
    from PyQt6.QtGui import QKeyEvent
    from PyQt6.QtWidgets import QApplication

    from gui.overlays import HueWheel
except Exception:  # pragma: no cover - a build without PyQt6 skips this module
    QEvent = Qt = QKeyEvent = QApplication = HueWheel = None

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def class_source(name):
    node = next(
        item for item in TREE.body
        if isinstance(item, ast.ClassDef) and item.name == name
    )
    return ast.unparse(node)


@unittest.skipUnless(QApplication is not None, "PyQt6 is not installed in this test environment")
class CustomizeAccessibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def test_customize_controls_have_accessible_names_and_purpose(self):
        source = class_source("CustomizeOverlay")
        for label in (
            "Customize assistant", "Assistant display name", "User display name",
            "Assistant Persona instructions", "Persona source status",
            "Open Persona library", "Unlink saved Persona reference",
            "Reset interface color to default", "Interface accent color hexadecimal value",
            "Apply assistant customization", "Cancel assistant customization",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("do not change the avatar, voice, identity or memory", source)
        self.assertIn("Choose assistant voice", source)

    def test_hue_wheel_exposes_name_value_and_keyboard_instructions(self):
        wheel = HueWheel("#ff0000")
        self.assertEqual(wheel.accessibleName(), "UI hue color wheel")
        self.assertIn("Current color #ff0000", wheel.accessibleDescription())
        self.assertEqual(wheel.focusPolicy(), Qt.FocusPolicy.StrongFocus)
        self.assertIn("Left/Right", wheel.accessibleDescription())

    def test_arrow_keys_change_hue_and_emit_preview(self):
        wheel = HueWheel("#ff0000")
        before = wheel._hue
        picked = []
        wheel.hue_picked.connect(picked.append)
        event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier)
        wheel.keyPressEvent(event)
        self.assertAlmostEqual(wheel._hue, (before + 1 / 360) % 1.0)
        self.assertEqual(picked, [wheel.color()])
        self.assertTrue(event.isAccepted())

    def test_shift_arrow_uses_larger_step_and_home_end_select_bounds(self):
        wheel = HueWheel("#ff0000")
        wheel.keyPressEvent(QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier
        ))
        self.assertAlmostEqual(wheel._hue, 10 / 360)
        wheel.keyPressEvent(QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Home, Qt.KeyboardModifier.NoModifier
        ))
        self.assertEqual(wheel._hue, 0.0)
        wheel.keyPressEvent(QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_End, Qt.KeyboardModifier.NoModifier
        ))
        self.assertAlmostEqual(wheel._hue, 359 / 360)

    def test_enter_or_space_commits_the_selected_color(self):
        wheel = HueWheel("#ff0000")
        committed = []
        wheel.hue_committed.connect(committed.append)
        wheel.keyPressEvent(QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Right, Qt.KeyboardModifier.NoModifier
        ))
        wheel.keyPressEvent(QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier
        ))
        self.assertEqual(committed, [wheel.color()])


if __name__ == "__main__":
    unittest.main()
