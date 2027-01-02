"""Capture the real Customize panel with an assistant-specific Gemini Live voice."""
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

from core import active_profile, paths
from core.runtime_identity import runtime_profile
from memory import config_manager


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="batman-p066-") as tmp:
        root = Path(tmp)
        paths._SOURCE_ROOT = root
        from gui import theme
        theme.BASE_DIR = root
        theme.CONFIG_DIR = root / "config"
        theme.API_FILE = theme.CONFIG_DIR / "api_keys.json"
        config_manager.BASE_DIR = root
        config_manager.CONFIG_DIR = theme.CONFIG_DIR
        config_manager.CONFIG_FILE = theme.API_FILE
        theme.CONFIG_DIR.mkdir()
        theme.API_FILE.write_text(
            json.dumps({"os_system": "Linux", "local_only": True, "voice_name": "Charon"}),
            encoding="utf-8",
        )

        active_profile.select_profile("edith")
        runtime_profile.cache_clear()
        config_manager.save_voice("Fenrir")

        app = QApplication.instance() or QApplication(['batman-tests'])
        app.setStyle("Fusion")
        from gui.window import MainWindow
        win = MainWindow("face.png")
        win.resize(1440, 900)
        win.show()
        QTest.qWait(1000)
        win._open_customize()
        QTest.qWait(300)
        overlay = win._customize_overlay
        assert overlay is not None
        assert overlay._sel_voice == "Fenrir", overlay._sel_voice
        assert config_manager.get_voice("edith") == "Fenrir"
        assert config_manager.get_voice("jarvis") == "Charon"
        assert win.grab().save(str(output / "BATMAN-P066-profile-voice.png"))
        win.close()
        app.processEvents()
        print("Actual Qt Customize panel loaded EDITH's saved voice without changing JARVIS.")


if __name__ == "__main__":
    main()
