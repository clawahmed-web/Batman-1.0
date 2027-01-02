"""P208.82 real Conversations-entry initialization with isolated local stores."""
import ast
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

try:  # PyQt6 is a desktop-only dependency; skip cleanly on headless CI images
    import PyQt6  # noqa: F401
except ImportError as exc:  # pragma: no cover
    raise unittest.SkipTest(f"PyQt6 is required for this module: {exc}")

from PyQt6.QtWidgets import QApplication, QDialog, QMainWindow, QMessageBox

from core.assistant_profiles import defaults
from core.storage_settings import LibraryStorageSettings, LibraryStorageSettingsStore
from core.assistant_session_store import AssistantSessionStore
from core.assistant_sessions import AssistantSessionRegistry
from gui.assistant_conversations import AssistantConversationHub


ROOT = Path(__file__).resolve().parents[1]


def _load_conversations_entry():
    """Compile the production MainWindow entry method without booting unrelated services."""
    source = (ROOT / "app/gui/window.py").read_text(encoding="utf-8")
    module = ast.parse(source, filename="app/gui/window.py")
    main_window = next(
        node for node in module.body
        if isinstance(node, ast.ClassDef) and node.name == "MainWindow"
    )
    method = next(
        node for node in main_window.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_open_assistant_conversations"
    )
    namespace = {"QMessageBox": QMessageBox}
    exec(compile(ast.Module(body=[method], type_ignores=[]), "app/gui/window.py", "exec"), namespace)
    return namespace[method.name]


class ConversationsHost(QMainWindow):
    _open_assistant_conversations = None

    def __init__(self):
        super().__init__()
        self._assistant_session_registry = None
        self._assistant_session_store = None
        self._assistant_storage_settings = None
        self._assistant_storage_settings_store = None
        self._assistant_storage_quota_manager = None
        self._assistant_backup_quota_manager = None
        self._assistant_archive_quota_manager = None
        self._assistant_archive_store = None
        self._assistant_conversation_service = None
        self._assistant_conversation_hub = None
        self._assistant_conversation_windows = {}
        self._open_assistant_conversation = MagicMock()
        self._forget_assistant_conversation = MagicMock()
        self._refresh_assistant_conversation_title = MagicMock()
        self._clear_assistant_conversation_history = MagicMock()
        self._can_delete_assistant_conversation = MagicMock(return_value=True)
        self._open_assistant_storage_settings = MagicMock()
        self._archive_assistant_conversation = MagicMock()
        self._open_assistant_archive = MagicMock()
        self._open_assistant_storage_review = MagicMock()


class ConversationsInitializationIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])
        cls.entry_method = _load_conversations_entry()
        ConversationsHost._open_assistant_conversations = cls.entry_method

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.conversations = self.root / "library" / "conversations"
        self.archive = self.root / "library" / "archive"
        self.backups = self.root / "library" / "backups"
        for path in (self.config, self.conversations, self.archive, self.backups):
            path.mkdir(parents=True, exist_ok=True)
        self.profiles = defaults()
        self.settings = LibraryStorageSettings(
            conversation_root=str(self.conversations),
            conversation_quota_bytes=64 * 1024 * 1024,
            archive_root=str(self.archive),
            archive_quota_bytes=32 * 1024 * 1024,
            backup_root=str(self.backups),
            backup_quota_bytes=32 * 1024 * 1024,
            warning_ratio=0.85,
        )
        LibraryStorageSettingsStore(self.config / "storage.json").save(self.settings)
        self.host = ConversationsHost()
        self.addCleanup(self.host.close)
        self.addCleanup(self.host.deleteLater)

    def _patch_entry_dependencies(self, *, data_root=None):
        root = data_root or (self.root / "default-data")
        stack = [
            patch("core.paths.config_dir", return_value=self.config),
            patch("core.paths.data", side_effect=lambda name: root / name),
            patch("core.assistant_profiles.initialize_profiles", return_value=self.profiles),
            patch("core.active_profile.get_active_profile", return_value=self.profiles["jarvis"]),
        ]
        for manager in stack:
            manager.start()
            self.addCleanup(manager.stop)

    def test_real_conversations_entry_builds_isolated_stores_hub_and_persists_profile_sessions(self):
        self._patch_entry_dependencies()
        with patch.object(QMessageBox, "warning") as warning, \
             patch.object(QMessageBox, "information") as information:
            self.host._open_assistant_conversations()

        self.assertIsInstance(self.host._assistant_session_store, AssistantSessionStore)
        self.assertIsInstance(self.host._assistant_session_registry, AssistantSessionRegistry)
        self.assertIsInstance(self.host._assistant_conversation_hub, AssistantConversationHub)
        self.assertEqual(self.host._assistant_storage_settings, self.settings)
        self.assertEqual(self.host._assistant_session_store._directory, self.conversations)
        self.assertEqual(self.host._assistant_session_store._backup_directory, self.backups)
        self.assertEqual(self.host._assistant_conversation_hub._profile.currentData(), "jarvis")
        self.assertIn("Conversations:", self.host._assistant_conversation_hub._storage_status.text())
        self.assertIn("Recovery backups:", self.host._assistant_conversation_hub._storage_status.text())
        self.assertTrue(self.host._assistant_conversation_hub._new.isEnabled())
        self.assertIsNone(self.host._assistant_conversation_service)
        warning.assert_not_called()
        information.assert_not_called()

        # Use the real hub action and real stores; only the provider/window callback is stubbed.
        self.host._assistant_conversation_hub._create()
        self.host._open_assistant_conversation.assert_called_once()
        self.assertEqual(self.host._assistant_session_registry.total_sessions, 1)
        self.assertTrue(self.host._assistant_session_store._path("jarvis").is_file())

        self.host._assistant_session_registry.create("edith", title="EDITH private session")
        edith_index = self.host._assistant_conversation_hub._profile.findData("edith")
        self.assertGreaterEqual(edith_index, 0)
        self.host._assistant_conversation_hub._profile.setCurrentIndex(edith_index)
        self.assertEqual(self.host._assistant_conversation_hub._list.count(), 1)
        self.assertIn("EDITH private session", self.host._assistant_conversation_hub._list.item(0).text())
        self.assertEqual(len(self.host._assistant_session_registry.list_sessions(profile_id="jarvis")), 1)
        self.assertEqual(len(self.host._assistant_session_registry.list_sessions(profile_id="edith")), 1)

        # Re-open the exact same on-disk stores through fresh adapters to prove restore works.
        restored_store = AssistantSessionStore(
            self.conversations,
            quota_manager=self.host._assistant_storage_quota_manager,
            backup_directory=self.backups,
            backup_quota_manager=self.host._assistant_backup_quota_manager,
        )
        restored = AssistantSessionRegistry(
            profile_exists=lambda profile_id: profile_id in self.profiles,
            store=restored_store,
            restore_profiles=tuple(self.profiles),
        )
        self.assertEqual(len(restored.list_sessions(profile_id="jarvis")), 1)
        self.assertEqual(len(restored.list_sessions(profile_id="edith")), 1)
        self.assertEqual(self.host._assistant_conversation_service, None)

    def test_corrupt_storage_settings_fail_closed_without_selecting_default_data_roots(self):
        (self.config / "storage.json").write_text("{broken", encoding="utf-8")
        self._patch_entry_dependencies()
        with patch.object(QMessageBox, "warning") as warning:
            self.host._open_assistant_conversations()
        self.assertIsNone(self.host._assistant_session_store)
        self.assertIsNone(self.host._assistant_session_registry)
        self.assertIsNone(self.host._assistant_conversation_hub)
        self.assertFalse((self.root / "default-data").exists())
        warning.assert_called_once()
        self.assertEqual(warning.call_args.args[1], "Storage settings unavailable")

    def test_first_run_storage_setup_cancel_does_not_create_default_library_roots(self):
        settings_file = self.config / "storage.json"
        settings_file.unlink()
        data_root = self.root / "uncreated-default-data"
        self._patch_entry_dependencies(data_root=data_root)

        class CancelSetup:
            def __init__(self, _store, *, defaults, parent=None):
                self.settings = defaults
            def exec(self):
                return QDialog.DialogCode.Rejected

        with patch("gui.storage_settings_dialog.StorageSettingsDialog", CancelSetup):
            with patch.object(QMessageBox, "warning") as warning:
                self.host._open_assistant_conversations()
        self.assertIsNone(self.host._assistant_session_store)
        self.assertIsNone(self.host._assistant_session_registry)
        self.assertIsNone(self.host._assistant_conversation_hub)
        self.assertFalse(data_root.exists())
        warning.assert_not_called()


if __name__ == "__main__":
    unittest.main()
