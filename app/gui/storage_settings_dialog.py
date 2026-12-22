"""First-run and ongoing Library storage settings dialog."""
from __future__ import annotations

import shutil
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
                legacy_data_exists = directory_has_entries(defaults.conversation_root)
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
        if self._allow_location_change:
            self._note.setText(
                "The folders are created only when BATMAN first writes data. "
                "Choose separate, non-overlapping folders. Existing data is not moved."
            )
        else:
            self._note.setText(
                "Storage locations are locked while this installation is using them. "
                "Changing a location requires the verified copy-and-restore migration flow; "
                "you can still change all three size limits here."
            )
        layout.addWidget(self._note)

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

    @staticmethod
    def _browse(field: QLineEdit) -> None:
        selected = QFileDialog.getExistingDirectory(
            field.window(), "Choose storage folder", field.text() or str(Path.home())
        )
        if selected:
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
            if self._current is not None and not self._allow_location_change:
                if (
                    settings.conversation_root != self._current.conversation_root
                    or settings.archive_root != self._current.archive_root
                    or settings.backup_root != self._current.backup_root
                ):
                    raise ValueError(
                        "Storage locations cannot change until the safe migration flow is available."
                    )
            self._store.save(settings)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Storage settings not saved", str(exc))
            return
        self._settings = settings
        self.accept()
