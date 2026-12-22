"""P178: confirmation, data-sharing approval and grant revocation are accessible."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "app" / "gui" / "overlays.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def class_source(name):
    node = next(
        item for item in TREE.body
        if isinstance(item, ast.ClassDef) and item.name == name
    )
    return ast.unparse(node)


class PermissionAccessibilityTests(unittest.TestCase):
    def test_sensitive_action_confirmation_names_safe_and_confirm_actions(self):
        source = class_source("ConfirmBanner")
        for label in (
            "Confirm sensitive action", "Sensitive action confirmation",
            "Cancel sensitive action",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("leave the requested action unapproved", source)
        self.assertIn("no.setDefault(True)", source)
        self.assertIn("no.setFocus()", source)

    def test_data_sharing_prompt_explains_once_always_and_deny(self):
        source = class_source("PermissionBanner")
        for label in (
            "Assistant data sharing approval", "Requested data sharing action",
            "Data sharing request details", "Permission duration and scope notice",
            "Allow this data sharing operation once",
            "Always allow this assistant pair and data category",
            "Deny data sharing request",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("Do not create a persistent permission grant", source)
        self.assertIn("does not grant device or filesystem access", source)
        self.assertIn("per-operation only", source)

    def test_permission_manager_labels_each_scoped_grant_and_revoke(self):
        source = class_source("PermissionManagerOverlay")
        for label in (
            "Permission manager", "Persistent permission scope and safety limits",
            "No persistent permissions", "Persistent grant:",
            "Revoke", "Close permission manager",
        ):
            with self.subTest(label=label):
                self.assertIn(label, source)
        self.assertIn("Allows", source)
        self.assertIn("Immediately remove this specific persistent data-sharing grant", source)
        self.assertIn("revoke_grant(a, r, s)", source)

    def test_scope_notice_preserves_security_boundaries(self):
        banner = class_source("PermissionBanner")
        manager = class_source("PermissionManagerOverlay")
        self.assertIn("named sender, recipient and data category", banner)
        self.assertIn("device or filesystem access", manager)
        self.assertIn("Private adult-fantasy data can never receive a permanent grant", manager)


if __name__ == "__main__":
    unittest.main()
