"""Capture the real BATMAN Qt window and verify profile selection semantics."""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QTest
from core import paths
from core.runtime_identity import runtime_profile
from core.active_profile import get_active_profile


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="batman-ui-") as tmp:
        paths._SOURCE_ROOT = Path(tmp)
        from gui import theme
        from memory import config_manager
        theme.BASE_DIR = Path(tmp)
        theme.CONFIG_DIR = Path(tmp) / "config"
        theme.API_FILE = theme.CONFIG_DIR / "api_keys.json"
        config_manager.BASE_DIR = Path(tmp)
        config_manager.CONFIG_DIR = theme.CONFIG_DIR
        config_manager.CONFIG_FILE = theme.API_FILE
        theme.CONFIG_DIR.mkdir()
        theme.API_FILE.write_text(
            json.dumps({"os_system": "Linux", "local_only": True}), encoding="utf-8"
        )
        from gui.window import MainWindow
        app = QApplication.instance() or QApplication(['batman-tests'])
        app.setStyle("Fusion")
        win = MainWindow("face.png")
        win.resize(1440, 900)
        win.show()
        QTest.qWait(1000)
        selector = win._profile_selector
        assert selector.count() == 7, selector.count()
        assert "separate conversation memory" in selector.toolTip().lower()
        assert {selector.itemData(i) for i in range(selector.count())} == {
            "alfred", "jarvis", "edith", "friday", "ultron", "vision", "karen"
        }
        assert win.grab().save(str(output / "BATMAN-P028.png"))
        selector.setCurrentIndex(selector.findData("vision"))
        app.processEvents()
        assert get_active_profile().id == "vision"
        assert runtime_profile().id == "alfred"
        assert win._profile_pending.text() == "RESTART TO APPLY"
        assert win.grab().save(str(output / "BATMAN-P028-selection.png"))
        win.close()
        app.processEvents()
        print("Actual Qt MainWindow captured; seven choices and restart boundary verified.")


if __name__ == "__main__":
    main()
