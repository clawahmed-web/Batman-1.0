"""P193: assistant selection and deferred restart state stay accessible."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
MAIN = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "MainWindow"
)


def method(name):
    return next(
        node for node in MAIN.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class ProfileRestartAccessibilityTests(unittest.TestCase):
    def test_initial_profile_header_labels_restart_status_and_refreshes_metadata(self):
        init = ast.unparse(method("_build_header"))
        self.assertIn('self._profile_pending.setAccessibleName("Assistant restart status")', init)
        self.assertIn("_refresh_profile_accessibility(profile_pending)", init)
        self.assertLess(init.index("lay.addWidget(self._profile_apply_btn)"),
                        init.index("_refresh_profile_accessibility(profile_pending)"))

    def test_pending_and_applied_states_update_selector_label_and_button_descriptions(self):
        helper = method("_refresh_profile_accessibility")
        module = ast.Module(body=[helper], type_ignores=[])
        ast.fix_missing_locations(module)

        class Stub:
            def __init__(self, value="", enabled=True):
                self.value = value
                self.enabled = enabled
                self.description = ""

            def currentText(self):
                return self.value

            def text(self):
                return self.value

            def isEnabled(self):
                return self.enabled

            def setAccessibleDescription(self, value):
                self.description = value

        namespace = {}
        exec(compile(module, "window.py", "exec"), namespace)
        selector = Stub("EDITH")
        pending_label = Stub("RESTART TO APPLY")
        apply_button = Stub(enabled=True)
        window = type("Window", (), {})()
        window._profile_selector = selector
        window._profile_pending = pending_label
        window._profile_apply_btn = apply_button

        namespace["_refresh_profile_accessibility"](window, True)
        self.assertIn("EDITH", selector.description)
        self.assertIn("next startup", selector.description)
        self.assertIn("EDITH", pending_label.description)
        self.assertIn("restart", apply_button.description.lower())
        self.assertIn("explicit confirmation", apply_button.description)

        namespace["_refresh_profile_accessibility"](window, False)
        self.assertIn("No assistant change", pending_label.description)
        self.assertIn("No restart", apply_button.description)

    def test_disabled_restart_button_reports_transition_in_progress(self):
        helper = method("_refresh_profile_accessibility")
        module = ast.Module(body=[helper], type_ignores=[])
        ast.fix_missing_locations(module)

        class Stub:
            def __init__(self, value="", enabled=True):
                self.value, self.enabled, self.description = value, enabled, ""

            def currentText(self):
                return self.value

            def text(self):
                return self.value

            def isEnabled(self):
                return self.enabled

            def setAccessibleDescription(self, value):
                self.description = value

        namespace = {}
        exec(compile(module, "window.py", "exec"), namespace)
        window = type("Window", (), {})()
        window._profile_selector = Stub("JARVIS")
        window._profile_pending = Stub("RESTART TO APPLY")
        window._profile_apply_btn = Stub(enabled=False)
        namespace["_refresh_profile_accessibility"](window, True)
        self.assertIn("transition is currently in progress", window._profile_apply_btn.description)

    def test_restart_state_refresh_updates_accessibility_after_reenabling_button(self):
        source = ast.unparse(method("_refresh_profile_restart_state"))
        self.assertIn("self._profile_pending.setText", source)
        self.assertIn("self._profile_apply_btn.setEnabled(True)", source)
        self.assertIn("_refresh_profile_accessibility(pending)", source)
        self.assertLess(source.index("setEnabled(True)"),
                        source.index("_refresh_profile_accessibility(pending)"))

    def test_profile_selection_failure_restores_accessible_description(self):
        source = ast.unparse(method("_select_next_profile"))
        self.assertIn("_refresh_profile_accessibility()", source)
        self.assertIn("blockSignals(False)", source)

    def test_restart_transition_updates_accessible_state_on_acceptance_failure(self):
        source = ast.unparse(method("_request_profile_restart"))
        self.assertIn("_refresh_profile_accessibility(True)", source)
        self.assertIn("setEnabled(False)", source)
        self.assertIn("setEnabled(True)", source)


if __name__ == "__main__":
    unittest.main()
