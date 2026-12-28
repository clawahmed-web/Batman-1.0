"""Size-aware manual storage review; every deletion is explicitly selected."""
from __future__ import annotations

import json
import html
import os
import stat
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFileDialog, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QVBoxLayout,
)

from core.assistant_session_store import AssistantSessionStore
from core.conversation_archive import ConversationArchiveStore
from core.storage_export import build_export_filename
from core.storage_item_transfer import StorageItemTransferService


class StorageReviewDialog(QDialog):
    def __init__(
        self, registry, profiles, settings, archive_before_delete, can_delete,
        on_delete, *, parent=None
    ):
        super().__init__(parent)
        self._registry = registry
        self._profiles = profiles
        self._settings = settings
        self._archive_before_delete = archive_before_delete
        self._can_delete = can_delete
        self._on_delete = on_delete
        self._sessions = {}
        self._items = {}
        self._encoder = AssistantSessionStore(settings.conversation_root)
        self.setWindowTitle("BATMAN — Manage Storage")
        self.setMinimumSize(640, 480)
        self.resize(780, 600)

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Select exactly which active conversations or recovery backups to remove. "
            "Conversation estimates approximate both live and recovery snapshot copies; "
            "storage-root totals are measured. "
            "Nothing is deleted until you choose an action and confirm it. "
            "Use the dedicated archive action below to permanently remove only the archived copies you select. "
            "Deleting a recovery backup removes that profile's last local fallback snapshot."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self._usage = QLabel()
        self._usage.setAccessibleName("Measured storage usage by category")
        self._usage.setWordWrap(True)
        layout.addWidget(self._usage)
        audit_actions = QHBoxLayout()
        self._refresh_audit = QPushButton("REFRESH STORAGE AUDIT")
        self._refresh_audit.setAccessibleDescription(
            "Re-scan all configured Conversations, Archive and Backups roots. "
            "The usage figures and item inventory are refreshed without changing files."
        )
        self._refresh_audit.clicked.connect(self.refresh)
        audit_actions.addWidget(self._refresh_audit)
        self._review_task_storage = QPushButton("REVIEW BACKGROUND TASKS")
        self._review_task_storage.setAccessibleDescription(
            "Open a separate inventory of background task bundles and export selected terminal tasks. "
            "Active tasks and bundles with unresolved inventory issues are protected."
        )
        self._review_task_storage.clicked.connect(self._open_task_storage_review)
        audit_actions.addWidget(self._review_task_storage)
        self._review_profile_assets = QPushButton("REVIEW ASSISTANT ASSETS")
        self._review_profile_assets.setAccessibleDescription(
            "Open a read-only item inventory of assistant profiles, saved Personas and avatar assets. "
            "No generic export, move or delete action is enabled."
        )
        self._review_profile_assets.clicked.connect(self._open_profile_asset_review)
        audit_actions.addWidget(self._review_profile_assets)
        self._audit_scope = QLabel("Measurements include configured active roots only; retained old migration sources are not counted.")
        self._audit_scope.setWordWrap(True)
        audit_actions.addWidget(self._audit_scope, 1)
        layout.addLayout(audit_actions)
        self._list = QListWidget()
        self._list.setAccessibleName("Select conversations and recovery backups for manual cleanup")
        self._list.itemChanged.connect(lambda *_: self._sync_actions())
        layout.addWidget(self._list, 1)

        actions = QHBoxLayout()
        self._archive_delete = QPushButton("ARCHIVE & DELETE SELECTED")
        self._archive_delete.setAccessibleDescription(
            "Archive selected active conversations before deleting them. Recovery backups "
            "must be selected separately for deletion without a new archive."
        )
        self._archive_delete.clicked.connect(self._archive_delete_selected)
        actions.addWidget(self._archive_delete)
        self._delete_archives = QPushButton("DELETE SELECTED ARCHIVED COPIES")
        self._delete_archives.setAccessibleDescription(
            "Permanently delete only the selected archived conversation copies after confirmation. "
            "Live conversations and recovery backups are not affected."
        )
        self._delete_archives.clicked.connect(self._delete_selected_archives)
        actions.addWidget(self._delete_archives)
        self._export_selected = QPushButton("EXPORT SELECTED FILES TO ANOTHER DRIVE")
        self._export_selected.setAccessibleDescription(
            "Copy selected archived conversations or recovery backup files to a folder you choose. "
            "The original managed items remain in place; this action never moves or deletes them."
        )
        self._export_selected.clicked.connect(self._export_selected_files)
        actions.addWidget(self._export_selected)
        self._move_selected = QPushButton("MOVE SELECTED ARCHIVES/BACKUPS TO ANOTHER DRIVE")
        self._move_selected.setAccessibleDescription(
            "Move only the selected archived conversations or recovery backups. "
            "The destination is verified before the original is removed; if removal "
            "fails, both copies are retained."
        )
        self._move_selected.clicked.connect(self._move_selected_files)
        actions.addWidget(self._move_selected)
        self._delete_no_backup = QPushButton("DELETE SELECTED WITHOUT BACKUP")
        self._delete_no_backup.setAccessibleDescription(
            "Delete selected conversations without an archive and permanently remove "
            "selected recovery backup files."
        )
        self._delete_no_backup.clicked.connect(self._delete_without_backup_selected)
        actions.addWidget(self._delete_no_backup)
        self._refresh_usage_button = QPushButton("REFRESH STORAGE MEASUREMENTS")
        self._refresh_usage_button.setAccessibleDescription(
            "Rescan each currently configured active storage root and update measured usage."
        )
        self._refresh_usage_button.clicked.connect(self.refresh)
        actions.addWidget(self._refresh_usage_button)
        self._close = QPushButton("CLOSE")
        self._close.clicked.connect(self.accept)
        actions.addWidget(self._close)
        layout.addLayout(actions)
        self.refresh()

    def _open_task_storage_review(self) -> None:
        from gui.task_storage_review_dialog import TaskStorageReviewDialog

        dialog = TaskStorageReviewDialog(parent=self)
        dialog.exec()
        self._refresh_usage()

    def _open_profile_asset_review(self) -> None:
        from gui.profile_asset_review_dialog import ProfileAssetReviewDialog

        dialog = ProfileAssetReviewDialog(parent=self)
        dialog.exec()
        self._refresh_usage()

    def _estimated_size(self, session) -> int:
        row = self._encoder._encode(session, session.profile_id)
        # A deleted session is removed from both the live snapshot and its
        # recovery snapshot, so estimate the combined space contribution.
        return 2 * len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))

    def _refresh_usage(self) -> None:
        try:
            from core.storage_review_audit import (
                format_storage_review_roots,
                format_storage_review_total,
                scan_storage_review_inventory,
            )
            inventory = scan_storage_review_inventory(self._settings)
            rows = [format_storage_review_total(inventory)]
            rows.extend(format_storage_review_roots(inventory))
            for usage in inventory.roots:
                if not usage.quota_bytes:
                    continue
                state = "full" if usage.full else ("warning" if usage.warning else "ok")
                rows.append(
                    "{} QUOTA: {} bytes remaining of {} (state: {})".format(
                        usage.label, usage.remaining_bytes, usage.quota_bytes, state
                    )
                )
            measured_at = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
            rows.append(
                f"Measured at {measured_at}. Only currently configured active roots are counted; "
                "retained old migration sources outside these roots are not included."
            )
        except (OSError, ValueError, RuntimeError) as exc:
            # A failed global overlap/safety check must not be presented as a
            # complete total. Keep the failure visible rather than summing
            # independently scanned roots that might overlap.
            rows = [
                "UNIFIED STORAGE AUDIT UNAVAILABLE — "
                + html.escape(str(exc))
                + ". No combined total is being reported."
            ]
        self._usage.setText("\n".join(rows))

    def refresh(self) -> None:
        self._refresh_usage_button.setEnabled(False)
        self._refresh_usage_button.setText("SCANNING STORAGE...")
        try:
            self._refresh_contents()
        except (OSError, ValueError, RuntimeError) as exc:
            self._usage.setText(
                self._usage.text()
                + "\nRefresh failed; the timestamp above identifies the last completed measurement. "
                + str(exc)
            )
            QMessageBox.warning(
                self, "Storage refresh incomplete",
                "The inventory could not be refreshed completely. The previous timestamped "
                "measurement is retained and must not be treated as current.\n\n" + str(exc),
            )
        finally:
            self._refresh_usage_button.setText("REFRESH STORAGE MEASUREMENTS")
            self._refresh_usage_button.setEnabled(True)

    def _refresh_contents(self) -> None:
        self._list.clear()
        self._sessions.clear()
        self._items.clear()
        decorated = []
        for profile_id in self._profiles:
            for session in self._registry.list_sessions(profile_id=profile_id):
                try:
                    size = self._estimated_size(session)
                except (TypeError, ValueError):
                    size = 0
                profile = self._profiles.get(session.profile_id)
                assistant_name = str(getattr(profile, "display_name", session.profile_id))
                decorated.append((size, assistant_name, session))
        decorated.sort(key=lambda row: (-row[0], row[2].created_at))
        backup_store = AssistantSessionStore(
            self._settings.conversation_root,
            backup_directory=self._settings.backup_root or None,
        )
        for size, assistant_name, session in decorated:
            pinned = " · PINNED" if session.pinned else ""
            has_conversation = True
            try:
                has_backup = backup_store._backup_path(session.profile_id).exists()
            except (OSError, ValueError):
                has_backup = False
            # Say plainly when a conversation has no recovery copy: deleting it then
            # leaves nothing behind to restore from.
            missing_backup = " · NO RECOVERY BACKUP" if has_conversation and not has_backup else ""
            item = QListWidgetItem(
                f"CONVERSATION · {session.title} · {assistant_name} · "
                f"{size / (1024 ** 2):.2f} MB estimated{pinned}{missing_backup}"
            )
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            key = f"session:{session.profile_id}:{session.session_id}"
            item.setData(Qt.ItemDataRole.UserRole, key)
            self._items[key] = ("session", session)
            self._sessions[session.session_id] = session
            self._list.addItem(item)

        # Legacy same-folder recovery copies remain visible after a
        # verified move to a separate Backups root. They still consume the
        # Conversations quota and may be removed only by explicit selection.
        legacy_store = AssistantSessionStore(self._settings.conversation_root)
        separate_backup_root = bool(
            self._settings.backup_root
            and Path(self._settings.backup_root).expanduser().absolute()
            != Path(self._settings.conversation_root).expanduser().absolute()
        )
        for profile_id, profile in self._profiles.items():
            path = legacy_store._legacy_backup_path(profile_id)
            try:
                info = path.lstat()
            except FileNotFoundError:
                continue
            except OSError:
                continue
            if not stat.S_ISREG(info.st_mode) or path.is_symlink():
                continue
            assistant_name = str(getattr(profile, "display_name", profile_id))
            label = "LEGACY RECOVERY BACKUP" if separate_backup_root else "RECOVERY BACKUP"
            item = QListWidgetItem(
                f"{label} · {assistant_name} · "
                f"{info.st_size / (1024 ** 2):.2f} MB · Conversations folder"
            )
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            key = f"legacy_backup:{profile_id}"
            item.setData(Qt.ItemDataRole.UserRole, key)
            self._items[key] = ("legacy_backup", profile_id, path)
            self._list.addItem(item)

        backup_root = self._settings.backup_root
        if backup_root:
            backup_store = AssistantSessionStore(
                self._settings.conversation_root,
                backup_directory=backup_root,
            )
            for profile_id, profile in self._profiles.items():
                path = backup_store._backup_path(profile_id)
                try:
                    info = path.lstat()
                except FileNotFoundError:
                    continue
                except OSError:
                    continue
                if not stat.S_ISREG(info.st_mode) or path.is_symlink():
                    continue
                assistant_name = str(getattr(profile, "display_name", profile_id))
                item = QListWidgetItem(
                    f"RECOVERY BACKUP · {assistant_name} · "
                    f"{info.st_size / (1024 ** 2):.2f} MB"
                )
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
                key = f"backup:{profile_id}"
                item.setData(Qt.ItemDataRole.UserRole, key)
                self._items[key] = ("backup", profile_id, path)
                self._list.addItem(item)

        archive_root = self._settings.archive_root
        if archive_root:
            try:
                archive_store = ConversationArchiveStore(archive_root)
                for archived in archive_store.list_archives():
                    profile = self._profiles.get(archived.session.profile_id)
                    assistant_name = archived.assistant_name or str(
                        getattr(profile, "display_name", archived.session.profile_id)
                    )
                    info = archived.path.lstat()
                    if not stat.S_ISREG(info.st_mode) or archived.path.is_symlink():
                        continue
                    item = QListWidgetItem(
                        f"ARCHIVED CONVERSATION · {archived.session.title} · "
                        f"{assistant_name} · {info.st_size / (1024 ** 2):.2f} MB"
                    )
                    item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    item.setCheckState(Qt.CheckState.Unchecked)
                    key = f"archive:{archived.session.profile_id}:{archived.session.session_id}"
                    item.setData(Qt.ItemDataRole.UserRole, key)
                    self._items[key] = ("archive", archived.session.profile_id, archived.session.session_id, archived.path)
                    self._list.addItem(item)
            except (OSError, ValueError, RuntimeError):
                # Usage summary remains available; unsafe or unreadable archive
                # entries are not offered as transfer candidates.
                pass

        self._refresh_usage()
        self._sync_actions()

    def _selected(self):
        selected = []
        for index in range(self._list.count()):
            item = self._list.item(index)
            if item.checkState() == Qt.CheckState.Checked:
                entry = self._items.get(item.data(Qt.ItemDataRole.UserRole))
                if entry is not None:
                    selected.append(entry)
        return selected

    def _sync_actions(self) -> None:
        selected = self._selected()
        archive_deletable = bool(selected) and all(
            entry[0] == "session" for entry in selected
        )
        self._archive_delete.setEnabled(
            archive_deletable and self._archive_before_delete is not None
        )
        deletable = bool(selected) and all(
            entry[0] in ("session", "backup", "legacy_backup")
            for entry in selected
        )
        self._delete_no_backup.setEnabled(deletable)
        transferable = bool(selected) and all(
            entry[0] in ("backup", "legacy_backup", "archive")
            for entry in selected
        )
        self._export_selected.setEnabled(transferable)
        self._move_selected.setEnabled(transferable)
        self._delete_archives.setEnabled(
            bool(selected) and all(entry[0] == "archive" for entry in selected)
        )

    def _confirm(self, selected, action: str) -> bool:
        sessions = [entry[1] for entry in selected if entry[0] == "session"]
        backups = [entry for entry in selected if entry[0] in ("backup", "legacy_backup")]
        archives = [entry for entry in selected if entry[0] == "archive"]
        pinned = sum(1 for session in sessions if session.pinned)
        detail = (
            f"{len(sessions)} active conversation(s), {len(archives)} archived copy/copies and "
            f"{len(backups)} recovery backup(s) "
            f"selected for {action}. "
            "Pinned items are included only because you explicitly selected them."
        )
        if pinned:
            detail += f" This includes {pinned} pinned conversation(s)."
        if archives:
            detail += " Archived copies selected for permanent deletion cannot be restored from this archive. Export them first if you need an external copy."
        if backups:
            detail += (
                " Deleting a recovery backup removes that copy. If it is the only "
                "valid fallback for the profile, recovery from that snapshot will no "
                "longer be possible."
            )
        return QMessageBox.question(
            self, "Confirm storage cleanup", detail,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) == QMessageBox.StandardButton.Yes

    @staticmethod
    def _fsync_directory(directory: Path) -> None:
        if os.name == "nt":
            return
        descriptor = None
        try:
            descriptor = os.open(directory, os.O_RDONLY)
            os.fsync(descriptor)
        except OSError:
            pass
        finally:
            if descriptor is not None:
                os.close(descriptor)

    def _delete_backup(self, profile_id: str, path: Path) -> None:
        root = Path(self._settings.backup_root).expanduser().absolute()
        expected = AssistantSessionStore(
            self._settings.conversation_root,
            backup_directory=root,
        )._backup_path(profile_id)
        if path != expected or path.parent != root:
            raise ValueError("Selected recovery backup is outside the configured Backups folder")
        quota = StorageQuotaManager(
            root,
            self._settings.backup_quota_bytes or self._settings.conversation_quota_bytes,
            warning_ratio=self._settings.warning_ratio,
        )
        quota.snapshot()
        try:
            info = path.lstat()
        except FileNotFoundError:
            return
        if not stat.S_ISREG(info.st_mode) or path.is_symlink():
            raise ValueError("Refusing to delete a non-regular or symbolic-link backup")
        path.unlink()
        self._fsync_directory(root)

    def _delete_legacy_backup(self, profile_id: str, path: Path) -> None:
        root = Path(self._settings.conversation_root).expanduser().absolute()
        expected = AssistantSessionStore(root)._legacy_backup_path(profile_id)
        if path != expected or path.parent != root:
            raise ValueError("Selected legacy backup is outside the Conversations folder")
        quota = StorageQuotaManager(
            root,
            self._settings.conversation_quota_bytes,
            warning_ratio=self._settings.warning_ratio,
        )
        quota.snapshot()
        try:
            info = path.lstat()
        except FileNotFoundError:
            return
        if not stat.S_ISREG(info.st_mode) or path.is_symlink():
            raise ValueError("Refusing to delete a non-regular or symbolic-link legacy backup")
        path.unlink()
        self._fsync_directory(root)

    def _apply_delete(self, selected, *, archive_first: bool) -> None:
        completed_sessions = 0
        completed_backups = 0
        completed_archives = 0
        skipped = []
        for entry in selected:
            kind = entry[0]
            if kind == "archive":
                _, profile_id, session_id, path = entry
                try:
                    root_value = self._settings.archive_root
                    if not root_value:
                        raise ValueError("Archive storage is not configured")
                    root = Path(root_value).expanduser().absolute()
                    archive_store = ConversationArchiveStore(root)
                    expected = archive_store._path(profile_id, session_id)
                    if Path(path).absolute() != expected.absolute():
                        raise ValueError("Selected archive is outside its expected profile/session path")
                    quota_bytes = self._settings.archive_quota_bytes
                    if quota_bytes is not None:
                        StorageQuotaManager(
                            root, quota_bytes, warning_ratio=self._settings.warning_ratio
                        ).snapshot()
                    deleted = archive_store.delete(
                        session_id, profile_id, confirmed=True
                    )
                    if deleted:
                        completed_archives += 1
                except (OSError, ValueError, RuntimeError, PermissionError) as exc:
                    skipped.append(profile_id + "/" + session_id + ": archive delete failed — " + str(exc))
                continue

            if kind == "session":
                session = entry[1]
                if not self._can_delete(session):
                    skipped.append(session.title + ": an assistant is still responding")
                    continue
                if archive_first:
                    try:
                        self._archive_before_delete(session)
                    except Exception as exc:
                        skipped.append(session.title + ": archive failed — " + str(exc))
                        continue
                try:
                    deleted = self._registry.delete(
                        session.session_id, profile_id=session.profile_id
                    )
                except (KeyError, ValueError, RuntimeError) as exc:
                    skipped.append(session.title + ": delete failed — " + str(exc))
                    continue
                if deleted:
                    self._on_delete(session.session_id)
                    completed_sessions += 1
                continue

            _, profile_id, path = entry
            active_sessions = self._registry.list_sessions(profile_id=profile_id)
            if any(not self._can_delete(session) for session in active_sessions):
                skipped.append(profile_id + ": an assistant is still responding")
                continue
            try:
                if kind == "legacy_backup":
                    self._delete_legacy_backup(profile_id, path)
                else:
                    self._delete_backup(profile_id, path)
                completed_backups += 1
            except (OSError, ValueError, RuntimeError) as exc:
                skipped.append(profile_id + ": recovery backup delete failed — " + str(exc))

        message = (
            f"Deleted {completed_sessions} active conversation(s), "
            f"{completed_archives} archived copy/copies and "
            f"{completed_backups} recovery backup(s)."
        )
        if skipped:
            message += "\n\nNot deleted:\n" + "\n".join(skipped)
        self.refresh()
        self._status_message(message)

    def _status_message(self, message: str) -> None:
        self._usage.setText(self._usage.text() + "\n" + message)

    def _archive_delete_selected(self) -> None:
        selected = self._selected()
        if selected and self._confirm(selected, "archive and delete") and all(
            entry[0] == "session" for entry in selected
        ):
            self._apply_delete(selected, archive_first=True)

    def _delete_selected_archives(self) -> None:
        selected = self._selected()
        if not selected or any(entry[0] != "archive" for entry in selected):
            return
        if self._confirm(selected, "permanently delete archived copies"):
            self._apply_delete(selected, archive_first=False)

    def _export_selected_files(self) -> None:
        """Copy explicitly selected archive/backup files to a user-chosen drive."""
        selected = self._selected()
        if not selected or any(
            entry[0] not in ("backup", "legacy_backup", "archive")
            for entry in selected
        ):
            return
        destination_root = QFileDialog.getExistingDirectory(
            self, "Choose export destination folder", str(Path.home())
        )
        if not destination_root:
            return
        roots = [
            self._settings.conversation_root,
            self._settings.archive_root,
            self._settings.backup_root,
        ]
        roots = [root for root in roots if root]
        try:
            transfer = StorageItemTransferService(roots)
            completed = []
            skipped = []
            destinations = set()
            for entry in selected:
                kind = entry[0]
                if kind == "archive":
                    _, profile_id, session_id, source_value = entry
                else:
                    _, profile_id, source_value = entry
                    session_id = ""
                source = Path(source_value)
                try:
                    filename = build_export_filename(
                        kind, profile_id, source, session_id
                    )
                    destination = Path(destination_root) / filename
                    normalized = os.path.normcase(str(destination.absolute()))
                    if normalized in destinations:
                        raise ValueError("Two selected items resolve to the same export filename")
                    destinations.add(normalized)
                    result = transfer.transfer(source, destination, operation="copy")
                    completed.append(
                        f"{filename} ({result.bytes_copied / (1024 ** 2):.2f} MB, "
                        f"SHA-256 {result.sha256})"
                    )
                except (OSError, ValueError, RuntimeError) as exc:
                    skipped.append(f"{source.name}: {exc}")
            summary = f"Exported {len(completed)} of {len(selected)} selected file(s)."
            if completed:
                summary += "\n\nCopied and verified:\n" + "\n".join(completed)
            if skipped:
                summary += "\n\nNot copied:\n" + "\n".join(skipped)
            QMessageBox.information(self, "Storage export result", summary)
            # Refresh both the measured roots and selectable inventory after
            # every explicit transfer action. External exports do not reduce
            # active-root usage because originals are deliberately retained.
            self.refresh()
            self._status_message(summary)
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Storage export unavailable", str(exc))

    def _move_selected_files(self) -> None:
        """Move explicitly selected archive/backup files after verified publication."""
        selected = self._selected()
        allowed_kinds = ("backup", "legacy_backup", "archive")
        if not selected or any(entry[0] not in allowed_kinds for entry in selected):
            return
        destination_root = QFileDialog.getExistingDirectory(
            self, "Choose another-drive destination folder", str(Path.home())
        )
        if not destination_root:
            return
        target_root = Path(destination_root).expanduser().absolute()
        roots = [
            self._settings.conversation_root,
            self._settings.archive_root,
            self._settings.backup_root,
        ]
        roots = [Path(root).expanduser().absolute() for root in roots if root]
        for managed_root in roots:
            if (
                target_root == managed_root
                or managed_root in target_root.parents
                or target_root in managed_root.parents
            ):
                QMessageBox.warning(
                    self, "Invalid move destination",
                    "Choose a destination folder outside all active BATMAN storage roots. "
                    "This prevents moving a managed item into another Library category.",
                )
                return
        detail = (
            f"Move {len(selected)} selected archived/recovery file(s) to:\n"
            f"{target_root}\n\n"
            "BATMAN first copies and verifies each destination with SHA-256. "
            "Only then does it remove that item's original file. If source removal "
            "fails or the source changes, the original is retained and both copies "
            "are reported. Active conversations cannot be moved with this action."
        )
        if QMessageBox.question(
            self, "Confirm verified storage move", detail,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            transfer = StorageItemTransferService([str(root) for root in roots])
            moved = []
            retained = []
            skipped = []
            destinations = set()
            for entry in selected:
                kind = entry[0]
                if kind == "archive":
                    _, profile_id, session_id, source_value = entry
                else:
                    _, profile_id, source_value = entry
                    session_id = ""
                source = Path(source_value)
                try:
                    if source.stat().st_dev == target_root.stat().st_dev:
                        raise ValueError(
                            "Choose a destination on a different drive from the selected source"
                        )
                    filename = build_export_filename(kind, profile_id, source, session_id)
                    destination = target_root / filename
                    normalized = os.path.normcase(str(destination.absolute()))
                    if normalized in destinations:
                        raise ValueError("Two selected items resolve to the same move filename")
                    destinations.add(normalized)
                    result = transfer.transfer(source, destination, operation="move")
                    detail = (
                        f"{filename} ({result.bytes_copied / (1024 ** 2):.2f} MB, "
                        f"SHA-256 {result.sha256})"
                    )
                    if result.source_retained:
                        retained.append(detail + " — verified destination created; original retained")
                    else:
                        moved.append(detail + " — original removed after verification")
                except (OSError, ValueError, RuntimeError) as exc:
                    skipped.append(f"{source.name}: {exc}")
            summary = f"Moved {len(moved)} of {len(selected)} selected file(s)."
            if moved:
                summary += "\n\nMoved and verified:\n" + "\n".join(moved)
            if retained:
                summary += "\n\nBoth copies retained for review:\n" + "\n".join(retained)
            if skipped:
                summary += "\n\nNot moved:\n" + "\n".join(skipped)
            QMessageBox.information(self, "Storage move result", summary)
            self.refresh()
            self._status_message(summary)
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Storage move unavailable", str(exc))

    def _delete_without_backup_selected(self) -> None:
        selected = self._selected()
        if selected and self._confirm(selected, "permanently delete without an archive backup"):
            self._apply_delete(selected, archive_first=False)
