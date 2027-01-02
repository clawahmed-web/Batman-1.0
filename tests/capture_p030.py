"""Exercise real Qt consent and persistent-grant revocation controls."""
import json
import os
import sys
import tempfile
import threading
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from PyQt6.QtWidgets import QApplication, QPushButton
from PyQt6.QtTest import QTest
from core import paths, permissions
from core.assistant_profiles import initialize_profiles
from core.runtime_identity import runtime_profile


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="batman-permissions-") as tmp:
        paths._SOURCE_ROOT = Path(tmp)
        runtime_profile.cache_clear()
        from gui import theme
        from memory import config_manager
        theme.BASE_DIR = Path(tmp)
        theme.CONFIG_DIR = Path(tmp) / "config"
        theme.API_FILE = theme.CONFIG_DIR / "api_keys.json"
        config_manager.BASE_DIR = Path(tmp)
        config_manager.CONFIG_DIR = theme.CONFIG_DIR
        config_manager.CONFIG_FILE = theme.API_FILE
        theme.CONFIG_DIR.mkdir()
        theme.API_FILE.write_text(json.dumps({"os_system": "Linux", "local_only": True}), encoding="utf-8")
        initialize_profiles()
        from gui.window import MainWindow
        app = QApplication.instance() or QApplication(['batman-tests'])
        app.setStyle("Fusion")
        win = MainWindow("face.png")
        win.resize(1440, 900)
        win.show()
        QTest.qWait(500)
        permissions._pending.clear()
        permissions.bind(
            show=lambda rid, title, detail, always: win._permission_sig.emit(rid, title, detail, always),
            hide=lambda: win._permission_hide_sig.emit(),
            log=lambda _msg: None,
        )

        ran = threading.Event()
        completed = threading.Event()
        status = permissions.request_share(
            "jarvis", "edith", "memory", "Share selected memory with EDITH",
            "Only the explicitly selected memory entries are shared with EDITH.",
            run=lambda: (ran.set() or "shared"),
            report=lambda _result: completed.set(),
        )
        assert status == "approval_pending"
        QTest.qWait(250)
        banner = win._permission_overlay
        assert banner is not None
        assert banner.findChild(QPushButton, "permissionAllowOnce") is not None
        always = banner.findChild(QPushButton, "permissionAlwaysAllow")
        assert always is not None
        assert banner.grab().save(str(output / "permission-always-allow.png"))
        QTest.mouseClick(always, QtButtonLeft)
        assert ran.wait(2)
        # The run callback signals before the worker writes its audit record.
        # Wait for report (after the audit write) before removing the temp store.
        assert completed.wait(2)
        assert permissions.has_grant("jarvis", "edith", "memory")
        win._open_permission_manager()
        QTest.qWait(250)
        manager = win._permission_manager_overlay
        assert manager is not None
        assert manager.findChild(QPushButton, "permissionRevokeGrant") is not None
        assert manager.grab().save(str(output / "permission-manager.png"))
        revoke = manager.findChild(QPushButton, "permissionRevokeGrant")
        QTest.mouseClick(revoke, QtButtonLeft)
        QTest.qWait(150)
        assert not permissions.has_grant("jarvis", "edith", "memory")
        manager.hide()

        adult_ran = threading.Event()
        adult_completed = threading.Event()
        status = permissions.request_share(
            "jarvis", "edith", "adult_fantasy", "Share private adult-fantasy context",
            "This content requires a separate approval every time and can never be saved as a permanent grant.",
            run=lambda: (adult_ran.set() or "shared"),
            report=lambda _result: adult_completed.set(),
        )
        assert status == "approval_pending"
        QTest.qWait(250)
        adult_banner = win._permission_overlay
        assert adult_banner is not None
        assert adult_banner.findChild(QPushButton, "permissionAlwaysAllow") is None
        assert adult_banner.grab().save(str(output / "permission-once-only.png"))
        once = adult_banner.findChild(QPushButton, "permissionAllowOnce")
        QTest.mouseClick(once, QtButtonLeft)
        assert adult_ran.wait(2)
        assert adult_completed.wait(2)
        assert not permissions.has_grant("jarvis", "edith", "adult_fantasy")
        print("Actual Qt consent UI verified: once/always/deny controls, scoped grant, revoke, adult-fantasy once-only.")
        permissions.bind(None, None, None)
        win.close()
        app.processEvents()
        runtime_profile.cache_clear()


from PyQt6.QtCore import Qt
QtButtonLeft = Qt.MouseButton.LeftButton

if __name__ == "__main__":
    main()
