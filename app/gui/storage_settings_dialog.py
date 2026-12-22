"""First-run and ongoing Library storage settings dialog."""
from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout,
)

from core.storage_settings import LibraryStorageSettings, directory_has_entries
from core.storage_quota import StorageQuotaManager


_GIB = 1024 ** 3


class StorageSettingsDialog(QDialog):
    """Choose independent local data roots and user-controlled size ceilings."""

    def __init__(
        self,
        settings_store,
        *,
        defaults: LibraryStorageSettings | None = None,
        current: LibraryStorageSettings | None = None,
        allow_location_change: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._store = settings_store
        self._current = current
        self._allow_location_change = bool(allow_location_change)
        initial = current or defaults
        if current is None and defaults is not None and self._allow_location_change:
            try:
                legacy_data_exists = any(
                    directory_has_entries(path)
                    for path in (
                        defaults.conversation_root,
                        defaults.archive_root,
                        defaults.backup_root,
                    )
                    if path
                )
            except ValueError:
                legacy_data_exists = True
            if legacy_data_exists:
                # Never switch away from an existing legacy conversation folder
                # until the verified migration flow is explicitly used.
                self._current = defaults
                self._allow_location_change = False
        if initial is None:
            raise ValueError("Initial storage settings are required")
        self._settings = initial
        self.migration_result = None
        self.setWindowTitle("BATMAN — Library Storage")
        self.setMinimumWidth(620)

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Choose where BATMAN keeps conversations, deleted-conversation archives, "
            "and recovery backups. Each location has its own size limit."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = QFormLayout()
        self._conversation_path = self._path_row(
            form, "Conversations", initial.conversation_root
        )
        self._archive_path = self._path_row(
            form, "Deleted archive", initial.archive_root or ""
        )
        self._backup_path = self._path_row(
            form, "Recovery backups", initial.backup_root or ""
        )
        self._conversation_quota = self._quota_field(initial.conversation_quota_bytes)
        self._archive_quota = self._quota_field(initial.archive_quota_bytes or 5 * _GIB)
        self._backup_quota = self._quota_field(initial.backup_quota_bytes or 5 * _GIB)
        form.addRow("Conversation Library limit", self._conversation_quota)
        form.addRow("Deleted archive limit", self._archive_quota)
        form.addRow("Recovery backup limit", self._backup_quota)

        self._warning_ratio = QDoubleSpinBox()
        self._warning_ratio.setRange(50.0, 99.0)
        self._warning_ratio.setDecimals(0)
        self._warning_ratio.setSuffix(" %")
        self._warning_ratio.setValue(float(initial.warning_ratio) * 100)
        form.addRow("Warn when usage reaches", self._warning_ratio)
        layout.addLayout(form)

        self._disk_status = QLabel()
        self._disk_status.setWordWrap(True)
        self._disk_status.setAccessibleName("Available disk space")
        layout.addWidget(self._disk_status)

        self._note = QLabel()
        self._note.setWordWrap(True)
        if self._current is None:
            self._note.setText(
                "Choose separate, non-overlapping folders. New folders are created when BATMAN writes data."
            )
        elif self._allow_location_change:
            self._note.setText(
                "Changing one existing location copies the data to a new folder, verifies every file, "
                "and switches only after verification. The old folder is retained as a safety copy."
            )
        else:
            self._note.setText(
                "Storage locations are locked while this installation is using them. "
                "Changing a location requires the verified copy-and-restore migration flow; "
                "you can still change all three size limits here."
            )
        layout.addWidget(self._note)

        self._recovery_button = QPushButton("Review interrupted storage migrations…")
        self._recovery_button.setAccessibleName("Review interrupted storage migrations")
        self._recovery_button.clicked.connect(self._review_pending_migrations)
        layout.addWidget(self._recovery_button)
        self._completed_migrations_button = QPushButton("Review completed storage migrations…")
        self._completed_migrations_button.setAccessibleName("Review completed storage migration manifests")
        self._completed_migrations_button.clicked.connect(self._review_completed_migrations)
        layout.addWidget(self._completed_migrations_button)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._set_location_editable(self._allow_location_change)
        for field in (self._conversation_path, self._archive_path, self._backup_path):
            field.textChanged.connect(self._refresh_disk_status)
        for field in (self._conversation_quota, self._archive_quota, self._backup_quota):
            field.valueChanged.connect(self._refresh_disk_status)
        self._refresh_disk_status()

    def _review_completed_migrations(self) -> None:
        from core.storage_migration import StorageMigrationService

        try:
            records = StorageMigrationService(self._store).list_completed_migrations()
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Migration audit unavailable", str(exc))
            return
        if not records:
            QMessageBox.information(
                self, "No completed migration records",
                "There are no completed migration manifests to review yet. "
                "New successful migrations will create a read-only audit record.",
            )
            return
        from PyQt6.QtWidgets import QInputDialog
        labels = []
        for item in records:
            destination_state = (
                "ACTIVE DESTINATION VERIFIED"
                if item["destination_active"] and item["destination_verified"]
                else "DESTINATION VERIFIED" if item["destination_verified"]
                else "DESTINATION REVIEW REQUIRED"
            )
            source_state = "RETAINED SOURCE MATCH" if item["source_verified"] else "SOURCE CHANGED/UNAVAILABLE"
            labels.append(
                f"{item['storage_kind']} · {destination_state} · {source_state} · "
                f"{item['files']} file(s) · {item['bytes'] / _GIB:.2f} GB · {item['created_at']}"
            )
        selected, accepted = QInputDialog.getItem(
            self, "Completed storage migration audit",
            "Select a migration to inspect. This report never deletes or changes either folder:",
            labels, 0, False,
        )
        if not accepted:
            return
        record = records[labels.index(selected)]
        source_detail = (
            f"Verified against manifest: {record['source_files']} file(s), "
            f"{record['source_bytes'] / _GIB:.2f} GB"
            if record["source_verified"] else f"NOT VERIFIED: {record['source_error']}"
        )
        destination_detail = (
            f"Verified against manifest: {record['destination_files']} file(s), "
            f"{record['destination_bytes'] / _GIB:.2f} GB"
            if record["destination_verified"] else f"NOT VERIFIED: {record['destination_error']}"
        )
        active_detail = (
            "This destination is the currently configured active storage root."
            if record["destination_active"]
            else "This destination is not the currently configured active root."
        )
        QMessageBox.information(
            self, "Completed migration manifest audit",
            f"Manifest ID: {record['manifest_id']}\n"
            f"Category: {record['storage_kind']}\n"
            f"Created: {record['created_at']}\n"
            f"Expected: {record['files']} file(s), {record['bytes'] / _GIB:.2f} GB\n\n"
            f"Original source: {record['source']}\n{source_detail}\n\n"
            f"Destination: {record['destination']}\n{destination_detail}\n\n"
            f"{active_detail}\n\n"
            "Both folders are left untouched. Use this report to decide manually "
            "whether the retained source should be kept or reviewed further.",
        )

    def _review_pending_migrations(self) -> None:
        from core.storage_migration import StorageMigrationError, StorageMigrationService

        try:
            service = StorageMigrationService(self._store)
            pending = service.list_pending_recoveries()
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Recovery review unavailable", str(exc))
            return
        if not pending:
            QMessageBox.information(
                self, "No interrupted migrations",
                "There are no pending verified storage copies to review.",
            )
            return
        from PyQt6.QtWidgets import QInputDialog
        labels = []
        for item in pending:
            if item.get("destination_verified"):
                source_detail = (
                    f"source now {item['source_files']} file(s), "
                    f"{item['source_bytes'] / _GIB:.2f} GB"
                )
                destination_detail = (
                    f"verified copy {item['destination_files']} file(s), "
                    f"{item['destination_bytes'] / _GIB:.2f} GB"
                )
                state = (
                    "ACTIVE ROOT · AUDIT RETRY AVAILABLE"
                    if item.get("destination_active")
                    else (
                        "SOURCE CHANGED · ACTIVATION BLOCKED"
                        if not item.get("source_verified")
                        else "SOURCE + COPY VERIFIED"
                    )
                )
            else:
                source_detail = "source measurement unavailable"
                destination_detail = "destination not verified"
                state = "REVIEW REQUIRED"
            labels.append(
                f"{item['storage_kind']} · {state} · {source_detail} · "
                f"{destination_detail} · {item['destination']}"
            )
        selected, accepted = QInputDialog.getItem(
            self, "Interrupted storage migrations",
            "Select a verified copy. The original folder is retained:",
            labels, 0, False,
        )
        if not accepted:
            return
        index = labels.index(selected)
        record = pending[index]
        if not record.get("destination_verified"):
            QMessageBox.warning(
                self, "Recovery copy requires manual review",
                "The retained source and/or copied destination no longer matches "
                "the recovery inventory. BATMAN will not activate or delete this "
                "copy automatically. Preserve both folders and inspect the paths "
                "shown in the recovery report.",
            )
            return
        if record.get("destination_active"):
            actions = ["Retry completed migration audit", "Cancel"]
        elif not record.get("source_verified"):
            actions = ["Discard copied folder (original remains active)", "Cancel"]
        else:
            actions = [
                "Keep and activate copied folder",
                "Discard copied folder (original remains active)",
                "Cancel",
            ]
        action, accepted = QInputDialog.getItem(
            self, "Resolve interrupted migration",
            "Choose what BATMAN should do with this verified copy:",
            actions, 0, False,
        )
        if not accepted or action == actions[-1]:
            return
        operation = (
            "activate"
            if action in {"Keep and activate copied folder", "Retry completed migration audit"}
            else "discard"
        )
        if operation == "discard":
            confirmation = QMessageBox.warning(
                self, "Permanently discard copied folder?",
                f"This permanently removes the verified destination copy at:\n{record['destination']}\n\n"
                "The original configured folder remains active and is not deleted. "
                "Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if confirmation != QMessageBox.StandardButton.Yes:
                return
        try:
            result = service.resolve_pending_recovery(
                record["recovery_id"], action=operation
            )
        except (OSError, ValueError, RuntimeError, StorageMigrationError) as exc:
            QMessageBox.warning(self, "Recovery not completed", str(exc))
            return
        if result.status in {"activated", "already-active"}:
            if result.manifest_error:
                QMessageBox.warning(
                    self, "Storage activated; audit record pending",
                    "The verified destination is active, but BATMAN could not save its "
                    "completed migration audit manifest. Both folders and the recovery "
                    "journal have been preserved. Reopen Storage Settings and retry the "
                    "completed migration audit.\n\n" + result.manifest_error,
                )
            elif result.journal_error:
                QMessageBox.warning(
                    self, "Storage active; recovery journal cleanup pending",
                    "The completed migration audit is saved, but BATMAN could not remove "
                    "the recovery journal. The journal is preserved and can be retried "
                    "without rewriting the existing audit manifest.\n\n" + result.journal_error,
                )
            elif result.manifest_id:
                QMessageBox.information(
                    self, "Storage recovery completed",
                    "The verified destination is active and its completed migration "
                    "audit manifest was saved. Manifest ID: " + result.manifest_id,
                )
            # Recovery changes the persisted root outside the normal Save path.
            # Refresh the dialog model and close it as Accepted so the owning
            # main window rebuilds every adapter against the newly active root.
            try:
                refreshed = self._store.load()
            except (OSError, ValueError, RuntimeError):
                refreshed = None
            if refreshed is None:
                # The activation call only returns after the settings save
                # succeeded. If a subsequent read is transiently unavailable,
                # derive the one changed root from the pre-activation model so
                # the owner still rebuilds adapters instead of using stale paths.
                field = {
                    "conversations": "conversation_root",
                    "archive": "archive_root",
                    "backups": "backup_root",
                }[record["storage_kind"]]
                base_settings = self._current or self._settings
                refreshed = replace(
                    base_settings, **{field: record["destination"]}
                )
                QMessageBox.warning(
                    self, "Storage settings reload delayed",
                    "The verified destination was activated. BATMAN will refresh "
                    "its storage adapters using the confirmed destination; reopen "
                    "Storage Settings to verify all saved preferences.",
                )
            self._settings = refreshed
            self._current = refreshed
            self._conversation_path.setText(refreshed.conversation_root)
            self._archive_path.setText(refreshed.archive_root or "")
            self._backup_path.setText(refreshed.backup_root or "")
            self._conversation_quota.setValue(refreshed.conversation_quota_bytes / _GIB)
            self._archive_quota.setValue((refreshed.archive_quota_bytes or 5 * _GIB) / _GIB)
            self._backup_quota.setValue((refreshed.backup_quota_bytes or 5 * _GIB) / _GIB)
            self._warning_ratio.setValue(refreshed.warning_ratio * 100)
            self.migration_result = None
            self.accept()
            return

        message = "The verified duplicate copy was discarded. The original remains active."
        QMessageBox.information(self, "Storage recovery complete", message)

    @staticmethod
    def _quota_field(value: int):
        field = QDoubleSpinBox()
        field.setRange(0.01, 1_000_000.0)
        field.setDecimals(2)
        field.setSuffix(" GB")
        field.setValue(value / _GIB)
        return field

    def _path_row(self, form: QFormLayout, label: str, value: str) -> QLineEdit:
        field = QLineEdit(value)
        field.setAccessibleName(label + " folder")
        browse = QPushButton("Browse…")
        browse.setAccessibleName("Choose " + label + " folder")
        browse.clicked.connect(lambda _checked=False, target=field: self._browse(target))
        row = QHBoxLayout()
        row.addWidget(field, 1)
        row.addWidget(browse)
        form.addRow(label, row)
        setattr(self, "_" + label.lower().replace(" ", "_") + "_browse", browse)
        return field

    def _set_location_editable(self, enabled: bool) -> None:
        for field in (self._conversation_path, self._archive_path, self._backup_path):
            field.setReadOnly(not enabled)
        for name in ("_conversations_browse", "_deleted_archive_browse", "_recovery_backups_browse"):
            button = getattr(self, name, None)
            if button is not None:
                button.setEnabled(enabled)

    def _browse(self, field: QLineEdit) -> None:
        selected = QFileDialog.getExistingDirectory(
            field.window(), "Choose a parent folder", field.text() or str(Path.home())
        )
        if not selected:
            return
        if self._current is not None and self._allow_location_change:
            from PyQt6.QtWidgets import QInputDialog
            folder_name, accepted = QInputDialog.getText(
                self, "New storage folder", "Name for the new destination folder:"
            )
            folder_name = folder_name.strip()
            if not accepted or not folder_name or Path(folder_name).name != folder_name:
                return
            field.setText(str(Path(selected) / folder_name))
        else:
            field.setText(selected)

    @staticmethod
    def _nearest_existing(path: str) -> Path | None:
        if not path.strip():
            return None
        candidate = Path(path).expanduser()
        while not candidate.exists() and candidate != candidate.parent:
            candidate = candidate.parent
        return candidate if candidate.exists() else None

    def _refresh_disk_status(self, *_args) -> None:
        rows = []
        for label, path_field, quota_field in (
            ("Conversations", self._conversation_path, self._conversation_quota),
            ("Archive", self._archive_path, self._archive_quota),
            ("Backups", self._backup_path, self._backup_quota),
        ):
            path = path_field.text().strip()
            if not path:
                rows.append(label + ": location not configured")
                continue
            quota_bytes = max(1, int(quota_field.value() * _GIB))
            try:
                usage = StorageQuotaManager(path, quota_bytes).snapshot()
                usage_text = (
                    f"{usage.used_bytes / _GIB:.2f} / {usage.quota_bytes / _GIB:.2f} GB used"
                )
            except (OSError, ValueError):
                usage_text = "usage unavailable (check folder access)"
            candidate = self._nearest_existing(path)
            if candidate is None:
                rows.append(label + ": " + usage_text + " · disk space unavailable")
                continue
            try:
                free = shutil.disk_usage(candidate).free
                rows.append(
                    f"{label}: {usage_text} · {free / _GIB:.2f} GB free on destination volume"
                )
            except OSError:
                rows.append(label + ": " + usage_text + " · free space unavailable")
        self._disk_status.setText("\n".join(rows))

    @property
    def settings(self) -> LibraryStorageSettings:
        return self._settings

    def _save(self) -> None:
        try:
            settings = LibraryStorageSettings(
                conversation_root=self._conversation_path.text().strip(),
                conversation_quota_bytes=max(1, int(self._conversation_quota.value() * _GIB)),
                archive_root=self._archive_path.text().strip() or None,
                archive_quota_bytes=max(1, int(self._archive_quota.value() * _GIB)),
                backup_root=self._backup_path.text().strip() or None,
                backup_quota_bytes=max(1, int(self._backup_quota.value() * _GIB)),
                warning_ratio=self._warning_ratio.value() / 100,
            )
            if self._current is not None:
                changes = []
                for kind, field_name in (
                    ("conversations", "conversation_root"),
                    ("archive", "archive_root"),
                    ("backups", "backup_root"),
                ):
                    old_path = getattr(self._current, field_name)
                    new_path = getattr(settings, field_name)
                    if old_path != new_path:
                        changes.append((kind, old_path, new_path))
                if changes and not self._allow_location_change:
                    raise ValueError("Storage location changes are disabled in this dialog.")
                if len(changes) > 1:
                    raise ValueError("Migrate one storage location at a time.")
                if changes:
                    kind, old_path, new_path = changes[0]
                    if old_path is not None and new_path is None:
                        raise ValueError("A configured storage folder cannot be removed without migration.")
                    if old_path is not None and new_path is not None:
                        from core.storage_migration import StorageMigrationService
                        # Copy/verify first, then commit the new root and all
                        # quota edits together in one atomic settings replacement.
                        self.migration_result = StorageMigrationService(self._store).migrate(
                            kind, new_path, settings_override=settings
                        )
                        settings = self._store.load()
                    else:
                        # A new category may use only an empty/nonexistent folder;
                        # never silently adopt unrelated files as BATMAN data.
                        if new_path and directory_has_entries(new_path):
                            raise ValueError(
                                "Choose an empty folder for a new storage category; "
                                "existing files will not be adopted or overwritten."
                            )
                        self._store.save(settings)
                else:
                    self._store.save(settings)
            else:
                # First-run path changes are allowed only for empty destinations.
                for field_name in (
                    "conversation_root", "archive_root", "backup_root"
                ):
                    old_path = getattr(self._settings, field_name)
                    new_path = getattr(settings, field_name)
                    if new_path and new_path != old_path and directory_has_entries(new_path):
                        raise ValueError(
                            "Choose an empty folder for new storage; existing files "
                            "will not be adopted or overwritten."
                        )
                self._store.save(settings)
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Storage settings not saved", str(exc))
            return
        self._settings = settings
        if self.migration_result is not None:
            result = self.migration_result
            message = (
                f"Storage migration completed. {result.files_copied} file(s), "
                f"{result.bytes_copied / _GIB:.2f} GB verified.\n"
                f"New active folder: {result.new_root}\n"
                f"Original folder retained: {result.old_root}"
            )
            if result.manifest_id:
                message += f"\nAudit manifest: {result.manifest_id}"
            elif result.manifest_error:
                message += (
                    "\nWARNING: the migration succeeded, but its audit manifest could not be saved. "
                    "Keep both folders and review the error: " + result.manifest_error
                )
            QMessageBox.information(self, "Storage migration completed", message)
        self.accept()
