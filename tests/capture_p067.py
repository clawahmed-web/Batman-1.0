"""Capture persona editing in the real BATMAN Customize panel."""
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
from core.assistant_profiles import initialize_profiles
from core.runtime_identity import runtime_profile
from memory import config_manager


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="batman-p067-") as tmp:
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
        app = QApplication.instance() or QApplication(['batman-tests'])
        app.setStyle("Fusion")
        from gui.window import MainWindow
        win = MainWindow("face.png")
        win.resize(1440, 900)
        win.show()
        QTest.qWait(800)
        win._open_customize()
        QTest.qWait(250)
        overlay = win._customize_overlay
        assert overlay is not None
        assert overlay._persona_input.toPlainText() == "Playful communicator"
        assert overlay._sel_voice == "Aoede"
        assert win.grab().save(str(output / "BATMAN-P067-persona-editor.png"))

        overlay._persona_input.setPlainText("Bright, playful\nand curious")
        overlay._save()
        saved = initialize_profiles()["edith"]
        assert saved.persona == "Bright, playful and curious", saved.persona
        assert runtime_profile().persona == "Playful communicator"
        assert initialize_profiles()["jarvis"].persona == "Formal manager"
        win.close()
        app.processEvents()
        print("Actual Qt Customize panel saved EDITH persona; running identity remained unchanged until restart.")


if __name__ == "__main__":
    main()
