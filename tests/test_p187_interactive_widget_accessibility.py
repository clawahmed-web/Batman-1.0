"""P187: custom action, routine and task rows are keyboard and screen-reader accessible."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "widgets.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def cls(name):
    return next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == name)


def method(owner, name):
    return next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == name)


class InteractiveWidgetAccessibilityTests(unittest.TestCase):
    def test_icon_buttons_are_focusable_and_keep_custom_names(self):
        button = cls("IconButton")
        init = ast.unparse(method(button, "__init__"))
        sync = ast.unparse(method(button, "_sync_accessible_metadata"))
        self.assertIn("FocusPolicy.StrongFocus", init)
        self.assertIn("setAccessibleName", sync)
        self.assertIn("setAccessibleDescription", sync)
        self.assertIn("self._auto_accessible_name", sync)
        self.assertIn("self._ACCESSIBLE_KINDS", sync)

    def test_routine_row_supports_enter_to_open_and_space_to_toggle(self):
        routine = cls("RoutineRow")
        init = ast.unparse(method(routine, "__init__"))
        update = ast.unparse(method(routine, "set_routine"))
        keys = ast.unparse(method(routine, "keyPressEvent"))
        self.assertIn("FocusPolicy.StrongFocus", init)
        self.assertIn("Next run", update)
        self.assertIn("setAccessibleDescription", update)
        self.assertIn("Key_Return", keys)
        self.assertIn("Key_Space", keys)
        self.assertIn("self.toggled.emit", keys)
        self.assertIn("self.clicked.emit", keys)

    def test_task_row_exposes_status_budget_and_latest_update_and_is_keyboard_operable(self):
        task = cls("TaskRow")
        update = ast.unparse(method(task, "set_task"))
        keys = ast.unparse(method(task, "keyPressEvent"))
        self.assertIn("Status:", update)
        self.assertIn("Time used:", update)
        self.assertIn("Latest update:", update)
        self.assertIn("setAccessibleDescription", update)
        self.assertIn("Key_Return", keys)
        self.assertIn("Key_Space", keys)

    def test_open_application_tiles_describe_foreground_action_and_minimized_state(self):
        apps = cls("AppTiles")
        init = ast.unparse(method(apps, "__init__"))
        update = ast.unparse(method(apps, "set_apps"))
        self.assertIn("Open applications", init)
        self.assertIn("Bring {name} to front", update)
        self.assertIn("is currently {state}", update)
        self.assertIn("No other applications are open", init)


if __name__ == "__main__":
    unittest.main()
