"""Item-level assistant asset review with narrowly scoped, verified exports."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QFileDialog, QInputDialog, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout,
)

from core.assistant_profiles import initialize_profiles
from core.avatar_model_store import AvatarModelStore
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
        self.setMinimumSize(680, 560)
        self.resize(820, 700)

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Review the files used by assistant profiles, saved Personas and avatar assets. "
            "Only saved Persona records and validated per-assistant VRM models have dedicated "
            "export actions. Profile registries, appearance settings, credentials and unknown "
            "configuration files are never offered for generic export, move or deletion. Persona import is versioned and never overwrites existing entries."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self._summary = QLabel()
        self._summary.setAccessibleName("Assistant asset inventory status")
        self._summary.setWordWrap(True)
        layout.addWidget(self._summary)

        self._list = QListWidget()
        self._list.setAccessibleName("Read-only assistant profile Persona and avatar asset inventory")
        layout.addWidget(self._list, 1)

        self._export_persona = QPushButton("EXPORT ONE SAVED PERSONA")
        self._export_persona.setAccessibleDescription(
            "Choose one saved Persona and export its validated record to a new JSON file."
        )
        self._export_persona.clicked.connect(self._export_persona_record)
        layout.addWidget(self._export_persona)

        self._import_persona = QPushButton("IMPORT SAVED PERSONA JSON")
        self._import_persona.setAccessibleDescription(
            "Restore one versioned Persona export without replacing any existing saved Persona."
        )
        self._import_persona.clicked.connect(self._import_persona_record)
        layout.addWidget(self._import_persona)

        self._export_avatar = QPushButton("EXPORT ONE ASSISTANT AVATAR MODEL")
        self._export_avatar.setAccessibleDescription(
            "Choose one assistant with an installed VRM model and export a validated copy."
        )
        self._export_avatar.clicked.connect(self._export_avatar_model)
        layout.addWidget(self._export_avatar)

        self._refresh = QPushButton("REFRESH ASSET INVENTORY")
        self._refresh.setAccessibleDescription(
            "Re-scan assistant profile, Persona and avatar files without changing them."
        )
        self._refresh.clicked.connect(self.refresh)
        layout.addWidget(self._refresh)

        close = QPushButton("CLOSE")
        close.clicked.connect(self.accept)
        layout.addWidget(close)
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
            f"Restored {result.persona.name} ({result.persona.id}).\\n"
            f"Source file retained.\\nSource SHA-256: {result.source_sha256}",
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
