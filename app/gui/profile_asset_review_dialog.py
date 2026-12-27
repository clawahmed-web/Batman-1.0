"""Item-level assistant asset review with narrowly scoped, verified exports."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QFileDialog, QInputDialog, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout,
)

from core.assistant_profiles import initialize_profiles
from core.avatar_model_store import AvatarModelStore
from core.avatar_model_restore import (
    import_vrm_model, list_avatar_model_backups, restore_avatar_model_backup,
)
from core.avatar_backup_archive import (
    export_retained_avatar_backup,
    list_retained_avatar_backups,
    restore_retained_avatar_backup,
)
from core.paths import config_dir
from core.persona_library import list_saved_personas
from core.profile_asset_export import export_avatar_model, export_saved_persona
from core.profile_asset_import import import_saved_persona_export
from core.profile_asset_review import scan_profile_asset_inventory


class ProfileAssetReviewDialog(QDialog):
    """Review all config assets; expose only validated Persona and VRM exports."""

    def __init__(self, *, parent=None, config_root=None):
        super().__init__(parent)
        self._config_root = Path(config_root) if config_root is not None else config_dir()
        self.setWindowTitle("BATMAN — Assistant Asset Review")
        self.setAccessibleName("BATMAN assistant asset review dialog")
        self.setMinimumSize(680, 560)
        self.resize(820, 700)

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Review the files used by assistant profiles, saved Personas and avatar assets. "
            "Only saved Persona records and validated per-assistant VRM models have dedicated "
            "export actions. Profile registries, appearance settings, credentials and unknown "
            "configuration files are never offered for generic export, move or deletion. Persona import is versioned and never overwrites existing entries."
        )
        intro.setAccessibleName("Assistant asset review instructions")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self._summary = QLabel()
        self._summary.setAccessibleName("Assistant asset inventory status")
        self._summary.setAccessibleDescription(
            "Reports whether the assistant asset inventory is available, empty, or requires review."
        )
        self._summary.setWordWrap(True)
        layout.addWidget(self._summary)

        self._list = QListWidget()
        self._list.setAccessibleName("Read-only assistant profile Persona and avatar asset inventory")
        self._list.setAccessibleDescription(
            "Use the arrow keys to inspect inventory entries. This list is read-only; actions are available in the tab order below."
        )
        layout.addWidget(self._list, 1)

        self._export_persona = QPushButton("EXPORT ONE SAVED PERSONA")
        self._export_persona.setAccessibleName("Export one saved Persona")
        self._export_persona.setAccessibleDescription(
            "Choose one saved Persona and export its validated record to a new JSON file."
        )
        self._export_persona.clicked.connect(self._export_persona_record)
        layout.addWidget(self._export_persona)

        self._import_persona = QPushButton("IMPORT SAVED PERSONA JSON")
        self._import_persona.setAccessibleName("Import saved Persona JSON")
        self._import_persona.setAccessibleDescription(
            "Restore one versioned Persona export without replacing any existing saved Persona."
        )
        self._import_persona.clicked.connect(self._import_persona_record)
        layout.addWidget(self._import_persona)

        self._export_avatar = QPushButton("EXPORT ONE ASSISTANT AVATAR MODEL")
        self._export_avatar.setAccessibleName("Export one assistant avatar model")
        self._export_avatar.setAccessibleDescription(
            "Choose one assistant with an installed VRM model and export a validated copy."
        )
        self._export_avatar.clicked.connect(self._export_avatar_model)
        layout.addWidget(self._export_avatar)

        self._import_avatar = QPushButton("IMPORT VRM MODEL FOR ASSISTANT")
        self._import_avatar.setAccessibleName("Import VRM model for assistant")
        self._import_avatar.setAccessibleDescription(
            "Import one validated VRM model. Replacing an existing model requires a separate confirmation and retains a backup."
        )
        self._import_avatar.clicked.connect(self._import_avatar_model)
        layout.addWidget(self._import_avatar)

        self._restore_avatar = QPushButton("RESTORE AVATAR MODEL BACKUP")
        self._restore_avatar.setAccessibleName("Restore avatar model backup")
        self._restore_avatar.setAccessibleDescription(
            "Choose a verified backup belonging to one assistant and restore it without deleting other backups."
        )
        self._restore_avatar.clicked.connect(self._restore_avatar_backup)
        layout.addWidget(self._restore_avatar)

        self._review_avatar_archive = QPushButton("REVIEW RETAINED AVATAR BACKUPS")
        self._review_avatar_archive.setAccessibleName("Review retained avatar backups")
        self._review_avatar_archive.setAccessibleDescription(
            "Review verified VRM backups for active and removed assistants, export a selected backup, "
            "or restore it only to its original assistant identity."
        )
        self._review_avatar_archive.clicked.connect(self._review_retained_avatar_backups)
        layout.addWidget(self._review_avatar_archive)

        self._refresh = QPushButton("REFRESH ASSET INVENTORY")
        self._refresh.setAccessibleName("Refresh asset inventory")
        self._refresh.setAccessibleDescription(
            "Re-scan assistant profile, Persona and avatar files without changing them."
        )
        self._refresh.clicked.connect(self.refresh)
        layout.addWidget(self._refresh)

        close = QPushButton("CLOSE")
        close.setAccessibleName("Close assistant asset review")
        close.setAccessibleDescription("Close this review dialog without changing any assets.")
        close.clicked.connect(self.accept)
        layout.addWidget(close)

        # Keep keyboard traversal deterministic and aligned with the visual action order.
        self.setTabOrder(self._list, self._export_persona)
        self.setTabOrder(self._export_persona, self._import_persona)
        self.setTabOrder(self._import_persona, self._export_avatar)
        self.setTabOrder(self._export_avatar, self._import_avatar)
        self.setTabOrder(self._import_avatar, self._restore_avatar)
        self.setTabOrder(self._restore_avatar, self._review_avatar_archive)
        self.setTabOrder(self._review_avatar_archive, self._refresh)
        self.setTabOrder(self._refresh, close)
        self.refresh()

    def _show_export_error(self, title: str, error: Exception) -> None:
        QMessageBox.warning(self, title, str(error))

    def _export_persona_record(self) -> None:
        try:
            personas = list_saved_personas()
        except (OSError, ValueError, RuntimeError) as exc:
            self._show_export_error("Persona export unavailable", exc)
            return
        if not personas:
            QMessageBox.information(self, "Persona export", "There are no saved Personas to export.")
            return
        labels = {f"{persona.name} ({persona.id})": persona for persona in personas}
        selected, accepted = QInputDialog.getItem(
            self, "Choose saved Persona", "Export exactly one saved Persona:",
            list(labels), 0, False,
        )
        if not accepted or selected not in labels:
            return
        persona = labels[selected]
        filename, _ = QFileDialog.getSaveFileName(
            self, "Export saved Persona",
            str(Path.home() / f"{persona.id}.json"),
            "BATMAN Persona JSON (*.json)",
        )
        if not filename:
            return
        try:
            result = export_saved_persona(persona.id, filename)
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            self._show_export_error("Persona export failed", exc)
            return
        QMessageBox.information(
            self, "Persona export complete",
            f"Exported {persona.name}.\n{result.bytes_written} bytes\nSHA-256: {result.sha256}",
        )

    def _import_persona_record(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self, "Import saved Persona",
            str(Path.home()),
            "BATMAN Persona JSON (*.json)",
        )
        if not filename:
            return
        choice = QMessageBox.question(
            self,
            "Confirm Persona restore",
            "Add this Persona to the saved Persona library? Existing entries will never be "
            "overwritten, and the selected export file will remain unchanged.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if choice != QMessageBox.StandardButton.Yes:
            return
        try:
            result = import_saved_persona_export(filename)
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            self._show_export_error("Persona import failed", exc)
            return
        QMessageBox.information(
            self, "Persona import complete",
            f"Restored {result.persona.name} ({result.persona.id}).\n"
            f"Source file retained.\nSource SHA-256: {result.source_sha256}",
        )
        self.refresh()

    def _export_avatar_model(self) -> None:
        try:
            profiles = initialize_profiles()
            store = AvatarModelStore(
                root=self._config_root / "avatars" / "models",
                allowed_profiles=profiles.keys(),
            )
            available = [
                profile for profile in profiles.values()
                if store.has_model(profile.id)
            ]
        except (OSError, ValueError, RuntimeError) as exc:
            self._show_export_error("Avatar export unavailable", exc)
            return
        if not available:
            QMessageBox.information(
                self, "Avatar export", "No assistant has an installed avatar model to export."
            )
            return
        labels = {f"{profile.display_name} ({profile.id})": profile for profile in available}
        selected, accepted = QInputDialog.getItem(
            self, "Choose assistant avatar", "Export the validated VRM model for:",
            list(labels), 0, False,
        )
        if not accepted or selected not in labels:
            return
        profile = labels[selected]
        filename, _ = QFileDialog.getSaveFileName(
            self, "Export assistant avatar model",
            str(Path.home() / f"{profile.id}-avatar.vrm"),
            "VRM avatar model (*.vrm)",
        )
        if not filename:
            return
        try:
            result = export_avatar_model(profile.id, filename, avatar_store=store,
                                         managed_root=self._config_root)
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            self._show_export_error("Avatar export failed", exc)
            return
        QMessageBox.information(
            self, "Avatar export complete",
            f"Exported {profile.display_name}'s VRM model.\n"
            f"{result.bytes_written} bytes\nSHA-256: {result.sha256}",
        )

    def _avatar_store_and_profiles(self):
        profiles = initialize_profiles()
        store = AvatarModelStore(
            root=self._config_root / "avatars" / "models",
            allowed_profiles=profiles.keys(),
        )
        return profiles, store

    def _choose_avatar_profile(self, profiles, *, title: str, prompt: str):
        labels = {f"{profile.display_name} ({profile.id})": profile for profile in profiles.values()}
        selected, accepted = QInputDialog.getItem(
            self, title, prompt, list(labels), 0, False,
        )
        if not accepted or selected not in labels:
            return None
        return labels[selected]

    def _import_avatar_model(self) -> None:
        try:
            profiles, store = self._avatar_store_and_profiles()
        except (OSError, ValueError, RuntimeError) as exc:
            self._show_export_error("Avatar import unavailable", exc)
            return
        profile = self._choose_avatar_profile(
            profiles, title="Choose assistant", prompt="Import this VRM model for:"
        )
        if profile is None:
            return
        filename, _ = QFileDialog.getOpenFileName(
            self, "Import VRM avatar model", str(Path.home()), "VRM avatar model (*.vrm)"
        )
        if not filename:
            return
        replacing = store.profile_dir(profile.id).exists() or store.profile_dir(profile.id).is_symlink()
        if replacing:
            choice = QMessageBox.warning(
                self, "Confirm avatar model replacement",
                f"{profile.display_name} already has an avatar model. Replace it? "
                "The current model will be retained as a restorable backup; no backup is deleted.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if choice != QMessageBox.StandardButton.Yes:
                return
        else:
            choice = QMessageBox.question(
                self, "Confirm avatar model import",
                f"Import this validated VRM model for {profile.display_name}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if choice != QMessageBox.StandardButton.Yes:
                return
        try:
            result = import_vrm_model(
                filename, profile.id, avatar_store=store, replace_existing=replacing
            )
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            self._show_export_error("Avatar import failed", exc)
            return
        backup_text = (
            f"\nPrevious model backup: {result['backup_id']}"
            if result["backup_id"] else "\nNo previous model needed backup."
        )
        QMessageBox.information(
            self, "Avatar import complete",
            f"Imported {profile.display_name}'s VRM model.\n"
            f"{result['size_bytes']} bytes\nSHA-256: {result['sha256']}{backup_text}",
        )
        self.refresh()

    def _restore_avatar_backup(self) -> None:
        try:
            profiles, store = self._avatar_store_and_profiles()
        except (OSError, ValueError, RuntimeError) as exc:
            self._show_export_error("Avatar restore unavailable", exc)
            return
        profile = self._choose_avatar_profile(
            profiles, title="Choose assistant", prompt="Restore an avatar backup for:"
        )
        if profile is None:
            return
        try:
            backups = list_avatar_model_backups(profile.id, avatar_store=store)
        except (OSError, ValueError, RuntimeError) as exc:
            self._show_export_error("Avatar backup review failed", exc)
            return
        if not backups:
            QMessageBox.information(
                self, "Avatar backup restore",
                f"No verified backups are available for {profile.display_name}.",
            )
            return
        labels = {
            f"{item['backup_id']} · {item['size_bytes']} bytes · {item['sha256'][:12]}": item
            for item in backups
        }
        selected, accepted = QInputDialog.getItem(
            self, "Choose avatar backup", "Restore this retained backup:",
            list(labels), 0, False,
        )
        if not accepted or selected not in labels:
            return
        backup = labels[selected]
        choice = QMessageBox.warning(
            self, "Confirm avatar backup restore",
            f"Restore the selected backup for {profile.display_name}? "
            "The current model, if present, will itself be retained as another backup.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if choice != QMessageBox.StandardButton.Yes:
            return
        try:
            result = restore_avatar_model_backup(
                profile.id, backup["backup_id"], avatar_store=store
            )
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            self._show_export_error("Avatar backup restore failed", exc)
            return
        QMessageBox.information(
            self, "Avatar backup restored",
            f"Restored backup {result['restored_backup_id']} for {profile.display_name}. "
            f"Current model backup: {result['current_model_backup_id'] or 'none'}.",
        )
        self.refresh()


    def _review_retained_avatar_backups(self) -> None:
        try:
            profiles, store = self._avatar_store_and_profiles()
            backups = list_retained_avatar_backups(
                avatar_store=store, active_profile_ids=profiles.keys()
            )
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            self._show_export_error("Retained avatar archive unavailable", exc)
            return
        if not backups:
            QMessageBox.information(
                self, "Retained avatar archive",
                "No verified retained VRM backups are available. No files were created or changed.",
            )
            return

        labels = {
            (
                f"{item['profile_id']} · "
                f"{'ACTIVE ASSISTANT' if item['profile_active'] else 'REMOVED ASSISTANT'} · "
                f"{item['backup_id']} · {item['size_bytes']} bytes · "
                f"{item['sha256'][:12]}"
            ): item
            for item in backups
        }
        selected, accepted = QInputDialog.getItem(
            self, "Review retained avatar backups",
            "Choose one verified backup. Original assistant ownership cannot be changed:",
            list(labels), 0, False,
        )
        if not accepted or selected not in labels:
            return
        backup = labels[selected]
        actions = ["EXPORT BACKUP PACKAGE"]
        if backup["profile_active"]:
            actions.append("RESTORE TO ORIGINAL ASSISTANT")
        action, accepted = QInputDialog.getItem(
            self, "Retained avatar backup action",
            f"Original owner: {backup['profile_id']}. Choose an action:",
            actions, 0, False,
        )
        if not accepted or action not in actions:
            return

        if action == "EXPORT BACKUP PACKAGE":
            filename, _ = QFileDialog.getSaveFileName(
                self, "Export retained VRM backup",
                str(Path.home() / f"{backup['profile_id']}-{backup['backup_id']}.zip"),
                "BATMAN VRM Backup Package (*.zip)",
            )
            if not filename:
                return
            choice = QMessageBox.warning(
                self, "Confirm retained backup export",
                f"Export backup {backup['backup_id']} for original assistant "
                f"{backup['profile_id']}? The source backup will remain unchanged.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if choice != QMessageBox.StandardButton.Yes:
                return
            try:
                result = export_retained_avatar_backup(
                    backup["profile_id"], backup["backup_id"], filename,
                    avatar_store=store,
                )
            except (OSError, ValueError, RuntimeError, KeyError) as exc:
                self._show_export_error("Retained backup export failed", exc)
                return
            QMessageBox.information(
                self, "Retained backup export complete",
                f"Exported original assistant {result['profile_id']} backup "
                f"{result['backup_id']}.\\n{result['export_size_bytes']} package bytes"
                f"\\nPackage SHA-256: {result['export_sha256']}",
            )
            return

        choice = QMessageBox.warning(
            self, "Confirm original-assistant restore",
            f"Restore backup {backup['backup_id']} to its original assistant "
            f"{backup['profile_id']}? The current avatar, if present, will be retained "
            "as another backup. Restoring to another assistant is not supported.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if choice != QMessageBox.StandardButton.Yes:
            return
        try:
            result = restore_retained_avatar_backup(
                backup["profile_id"], backup["backup_id"],
                avatar_store=store, active_profile_ids=profiles.keys(),
            )
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            self._show_export_error("Retained backup restore failed", exc)
            return
        QMessageBox.information(
            self, "Retained backup restored",
            f"Restored {result['restored_backup_id']} to original assistant "
            f"{backup['profile_id']}. Current model backup: "
            f"{result['current_model_backup_id'] or 'none'}.",
        )
        self.refresh()

    def refresh(self) -> None:
        self._list.clear()
        try:
            root = scan_profile_asset_inventory(config_root=self._config_root)
        except (OSError, ValueError, RuntimeError) as exc:
            self._summary.setText(
                "ASSISTANT ASSET INVENTORY UNAVAILABLE — "
                + str(exc)
                + ". Export actions remain domain-scoped and no generic file actions are available."
            )
            return

        if root.status == "unavailable" or root.measured_bytes is None:
            self._summary.setText(
                "ASSISTANT ASSET INVENTORY UNAVAILABLE — review required. "
                "No generic file actions are available."
            )
            return
        if root.status == "not_created":
            self._summary.setText(
                "Assistant asset directory has not been created. No files were created by this review."
            )
            return

        self._summary.setText(
            f"{len(root.entries)} item(s) · {root.measured_bytes / (1024 ** 2):.2f} MB measured "
            "· DOMAIN-SCOPED ASSET ACTIONS"
        )
        for entry in root.entries:
            relative = Path(entry.relative_path)
            label = f"{relative.as_posix()} · {entry.size_bytes / (1024 ** 2):.3f} MB"
            label += " · SYMBOLIC LINK — NOT ACTIONABLE" if entry.symbolic_link else " · REVIEW ONLY"
            item = QListWidgetItem(label)
            item.setToolTip(
                "Relative path: " + relative.as_posix()
                + "\nOnly separately validated Persona and VRM export/restore actions are available."
            )
            self._list.addItem(item)


__all__ = ["ProfileAssetReviewDialog"]
