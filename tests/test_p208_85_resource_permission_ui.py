"""P208.85: resource-permission UI is separate, accessible and wired to its broker."""
import ast
import os
from pathlib import Path
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:  # PyQt6 is a desktop-only dependency; skip cleanly on headless CI images
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication, QLabel, QPushButton
from gui.overlays import ResourcePermissionBanner

_APP = QApplication.instance() or QApplication(['batman-tests'])

ROOT = Path(__file__).resolve().parents[1]


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


def class_source(path, name):
    tree = ast.parse(source(path))
    node = next(
        item for item in tree.body
        if isinstance(item, ast.ClassDef) and item.name == name
    )
    return ast.unparse(node)


class ResourcePermissionUiTests(unittest.TestCase):
    def test_real_qt_banner_displays_exact_target_and_emits_once(self):
        banner = ResourcePermissionBanner(
            "request-1", "jarvis", "file", "read",
            "/tmp/private-report.txt", "Read report", "Review this file.",
            True,
        )
        self.addCleanup(banner.deleteLater)
        self.assertEqual(banner.accessibleName(), "Operating system resource permission")
        target = next(
            label for label in banner.findChildren(QLabel)
            if label.accessibleName() == "Exact resource identity"
        )
        self.assertEqual(target.text(), "/tmp/private-report.txt")
        always = banner.findChild(QPushButton, "resourcePermissionAlwaysAllow")
        self.assertIsNotNone(always)
        emitted = []
        banner.answered.connect(lambda request_id, choice: emitted.append((request_id, choice)))
        banner.findChild(QPushButton, "resourcePermissionAllowOnce").click()
        self.assertEqual(emitted, [("request-1", "once")])

    def test_real_qt_banner_hides_persistent_choice_for_mutations(self):
        banner = ResourcePermissionBanner(
            "request-2", "edith", "file", "write",
            "/tmp/report.txt", "Write report", "Replace this file.",
            False,
        )
        self.addCleanup(banner.deleteLater)
        self.assertIsNone(banner.findChild(QPushButton, "resourcePermissionAlwaysAllow"))
        emitted = []
        banner.answered.connect(lambda request_id, choice: emitted.append((request_id, choice)))
        banner.findChild(QPushButton, "resourcePermissionDeny").click()
        self.assertEqual(emitted, [("request-2", "deny")])

    def test_real_qt_banner_window_close_denies(self):
        banner = ResourcePermissionBanner(
            "request-3", "jarvis", "link", "open",
            "https://example.com/#section", "Open link", "Open exact URL.",
            False,
        )
        self.addCleanup(banner.deleteLater)
        emitted = []
        banner.answered.connect(lambda request_id, choice: emitted.append((request_id, choice)))
        banner.show()
        banner.close()
        self.assertEqual(emitted, [("request-3", "deny")])

    def test_resource_banner_names_exact_resource_scope_and_safe_choices(self):
        banner = class_source("app/gui/overlays.py", "ResourcePermissionBanner")
        for text in (
            "Operating system resource permission",
            "Device resource access request",
            "Resource permission scope",
            "Requested resource operation",
            "Exact resource details",
            "Exact resource identity",
            "Resource permission duration and scope notice",
            "Allow this resource operation once",
            "Deny operating system resource access",
            "resourcePermissionAllowOnce",
            "resourcePermissionDeny",
        ):
            with self.subTest(text=text):
                self.assertIn(text, banner)
        self.assertIn("if allow_always:", banner)
        self.assertIn("resourcePermissionAlwaysAllow", banner)
        self.assertIn("deny.setDefault(True)", banner)
        self.assertIn("deny.setFocus()", banner)
        self.assertIn("self.answered.emit(self.request_id", banner)
        self.assertIn("deny", banner)
        self.assertIn("def _do_close(self)", banner)
        self.assertIn("def closeEvent(self, event)", banner)

    def test_resource_banner_explains_persistent_grant_limits(self):
        banner = class_source("app/gui/overlays.py", "ResourcePermissionBanner")
        self.assertIn("exact-resource read/list access", banner)
        self.assertIn("This operation is one-time only", banner)
        self.assertIn("exact resource and read/list operation only", banner)

    def test_main_window_marshals_resource_permission_surface_to_qt_thread(self):
        window = source("app/gui/window.py")
        for text in (
            "_resource_permission_sig = pyqtSignal(str, str, str, str, str, str, str, bool)",
            "_resource_permission_hide_sig = pyqtSignal()",
            "_resource_permission_sig.connect(self._show_resource_permission_banner)",
            "_resource_permission_hide_sig.connect(self._hide_resource_permission_banner)",
            "ResourcePermissionBanner(",
            "resolve(request_id, choice)",
        ):
            with self.subTest(text=text):
                self.assertIn(text, window)

    def test_ui_facade_and_runtime_bind_resource_permission_callbacks(self):
        ui = source("app/ui.py")
        main = source("app/main.py")
        self.assertIn("def show_resource_permission(", ui)
        self.assertIn("_resource_permission_sig.emit(", ui)
        self.assertIn("def hide_resource_permission(", ui)
        self.assertIn("resource_permission_gate.bind(", main)
        self.assertIn("show = self.ui.show_resource_permission", main)
        self.assertIn("hide = self.ui.hide_resource_permission", main)
        self.assertIn("_atexit.register(resource_permission_gate.unbind)", main)

    def test_resource_permission_path_is_not_routed_through_data_sharing_manager(self):
        window = source("app/gui/window.py")
        broker = source("app/core/resource_permission_requests.py")
        self.assertIn("from core.resource_permission_requests import resolve", window)
        self.assertNotIn("from core.permissions import resolve_request", window[
            window.index("def _on_resource_permission_answered"):
            window.index("def _open_assistant_conversations")
        ])
        self.assertIn("ResourceCapabilityManager", broker)
        self.assertNotIn("from core.permissions import", broker)


if __name__ == "__main__":
    unittest.main()
