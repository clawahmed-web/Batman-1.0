"""Capture custom assistant creation through the real profile selector."""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from PyQt6.QtCore import QTimer
from PyQt6.QtCore import Qt\nfrom PyQt6.QtWidgets import QApplication

from core import active_profile, paths, profile_voice_store
from core.assistant_profiles import initialize_profiles
from core.avatar_model_store import AvatarModelStore
from core.runtime_identity import runtime_profile
from memory import config_manager


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="batman-p071-ui-") as tmp:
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

        active_profile.select_profile("jarvis")
        runtime_profile.cache_clear()
        app = QApplication.instance() or QApplication([])
        app.setStyle("Fusion")
        from gui.window import MainWindow
        from gui.agent_tasks import AgentTaskPanel
        win = MainWindow("face.png")
        win.resize(1440, 900)
        win.show()

        def fill_dialog():
            dialog = app.activeModalWidget()
            assert dialog is not None, "Create assistant dialog did not open"
            dialog.id_input.setText("scout")
            dialog.name_input.setText("SCOUT")
            dialog.persona_input.setPlainText("Curious research and fact-checking assistant")
            dialog.accept()

        QTimer.singleShot(150, fill_dialog)
        win._open_create_profile()

        profiles = initialize_profiles()
        assert profiles["scout"].display_name == "SCOUT"
        assert win._profile_selector.findData("scout") >= 0
        assert active_profile.get_active_profile().id == "scout"
        assert runtime_profile().id == "jarvis"
        assert profile_voice_store.get_profile_voice("scout") == "Charon"
        assert AvatarModelStore(root / "models").profile_dir("scout").name == "scout"

        class IdleRuntime:
            def submit(self, *args, **kwargs):
                raise AssertionError("Task submission is not part of this capture")

        panel = AgentTaskPanel(IdleRuntime(), "jarvis", win)
        assert any(\n            panel.recipient.item(index).data(Qt.ItemDataRole.UserRole) == "scout"\n            for index in range(panel.recipient.count())\n        ), "New assistant is missing from the multi-recipient task list"
        panel.close()
        assert win.grab().save(str(output / "BATMAN-P071-custom-assistant.png"))
        runtime_profile.cache_clear()
        assert runtime_profile().id == "scout"
        win.close()
        app.processEvents()
        print("Custom SCOUT profile created in Qt; task panel, voice and avatar stores recognize its stable ID.")


if __name__ == "__main__":
    main()
