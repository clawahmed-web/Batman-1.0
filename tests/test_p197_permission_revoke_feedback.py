"""P197: Permission Manager announces grant revocation outcomes accessibly."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
MANAGER = next(
    node for node in TREE.body
    if isinstance(node, ast.ClassDef) and node.name == "PermissionManagerOverlay"
)


def method(name):
    return next(
        node for node in MANAGER.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


class PermissionRevokeFeedbackTests(unittest.TestCase):
    def test_rebuild_exposes_persistent_action_status_to_assistive_technology(self):
        source = ast.unparse(method("_rebuild"))
        self.assertIn("self._status_message", source)
        self.assertIn("setAccessibleName('Permission manager action status')", source)
        self.assertIn("setAccessibleDescription(self._status_message)", source)

    def test_revoke_button_routes_through_status_preserving_handler(self):
        source = ast.unparse(method("_rebuild"))
        self.assertEqual(source.count("self._revoke_grant(a, r, s)"), 1)
        self.assertNotIn(
            "revoke_grant(a, r, s)",
            source.replace("self._revoke_grant(a, r, s)", ""),
        )

    def test_revoke_handler_reports_success_and_missing_grant(self):
        source = ast.unparse(method("_revoke_grant"))
        self.assertIn("Revoked", source)
        self.assertIn("was not found", source)
        self.assertIn("QTimer.singleShot(0, self._rebuild)", source)

    def test_revoke_handler_reports_expected_storage_and_validation_failures(self):
        source = ast.unparse(method("_revoke_grant"))
        for error in ("ValueError", "OSError", "RuntimeError"):
            with self.subTest(error=error):
                self.assertIn(error, source)
        self.assertIn("type(exc).__name__", source)
        self.assertIn("Could not revoke", source)

    def test_revoke_remains_scoped_to_the_selected_sender_recipient_and_category(self):
        source = ast.unparse(method("_revoke_grant"))
        self.assertIn("revoke_grant(sender, recipient, scope)", source)
        rebuild = ast.unparse(method("_rebuild"))
        self.assertIn("grant['sender']", rebuild)
        self.assertIn("grant['recipient']", rebuild)
        self.assertIn("grant['scope']", rebuild)

    def test_empty_grant_state_keeps_the_revocation_outcome_visible(self):
        source = ast.unparse(method("_rebuild"))
        self.assertLess(source.index("self._layout.addWidget(status)"),
                        source.index("if not grants"))
        self.assertIn("No persistent sharing grants", source)


if __name__ == "__main__":
    unittest.main()
