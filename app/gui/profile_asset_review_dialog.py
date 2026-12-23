"""Read-only item-level review for assistant profile, Persona and avatar assets."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import QDialog, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from core.profile_asset_review import scan_profile_asset_inventory


class ProfileAssetReviewDialog(QDialog):
    """Show every measured configuration asset without generic file actions."""

    def __init__(self, *, parent=None, config_root=None):
        super().__init__(parent)
        self._config_root = config_root
        self.setWindowTitle("BATMAN — Assistant Asset Review")
        self.setMinimumSize(680, 480)
        self.resize(820, 620)

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Review the files used by assistant profiles, saved Personas and avatar assets. "
            "This screen is read-only: unknown configuration files are never offered for "
            "generic export, move or deletion."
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

    def refresh(self) -> None:
        self._list.clear()
        try:
            root = scan_profile_asset_inventory(config_root=self._config_root)
        except (OSError, ValueError, RuntimeError) as exc:
            self._summary.setText(
                "ASSISTANT ASSET INVENTORY UNAVAILABLE — "
                + str(exc)
                + ". No item actions are available."
            )
            return

        if root.status == "unavailable" or root.measured_bytes is None:
            self._summary.setText(
                "ASSISTANT ASSET INVENTORY UNAVAILABLE — review required. "
                "No item actions are available."
            )
            return
        if root.status == "not_created":
            self._summary.setText(
                "Assistant asset directory has not been created. No files were created by this review."
            )
            return

        self._summary.setText(
            f"{len(root.entries)} item(s) · {root.measured_bytes / (1024 ** 2):.2f} MB measured "
            "· READ-ONLY REVIEW"
        )
        base = Path(root.path)
        for entry in root.entries:
            relative = Path(entry.relative_path)
            label = (
                f"{relative.as_posix()} · {entry.size_bytes / (1024 ** 2):.3f} MB"
            )
            if entry.symbolic_link:
                label += " · SYMBOLIC LINK — NOT ACTIONABLE"
            else:
                label += " · REVIEW ONLY"
            item = QListWidgetItem(label)
            item.setToolTip(
                "Relative path: "
                + relative.as_posix()
                + "\nNo export, move or delete action is enabled for this item."
            )
            self._list.addItem(item)


__all__ = ["ProfileAssetReviewDialog"]
