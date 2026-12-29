"""The installer window: what will be written, what it needs you to agree to, and Repair.

The window does not decide anything on its own. It shows the payload the installer
carries, asks for the model agreements the plan requires, installs into the per-user
folder, updates an existing copy, and can run the repair - all through the modules
that already hold the rules (``core.installer``, ``core.installer_consent``,
``core.installer_repair``, ``core.installer_update``).

Every action that changes the folder writes one audit entry naming the actor (the
user) and the executor (this window), so the log answers "who asked and who did it".

The buttons are different things and the window keeps them apart: INSTALL is for a
folder with no copy in it, UPDATE moves an existing copy to the version this installer
carries (keeping every replaced file and a full backup under ``old/<version>/``),
REPAIR fixes a copy in place without changing its version, and BACK UP / RESTORE THE
LAST BACKUP take and put back a whole snapshot.

Every action reports its outcome in the window itself, including the ones that
changed nothing, so a silent failure cannot look like success.
"""
from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QTextEdit, QVBoxLayout,
)

from core import audit_log, install_backup, installer, installer_consent as consent
from core import installer_repair as repair
from core import installer_update as update


class InstallerWindow(QDialog):
    """Install, or repair, an installed copy - with the payload the installer carries."""

    def __init__(self, payload_root, target=None, *, version: str = "1.0",
                 sources=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("BATMAN installer")
        self.setMinimumWidth(680)
        self._payload = Path(payload_root)
        self._target = Path(target) if target is not None else installer.default_target()
        self._version = version
        self._sources = sources or {}
        self._agreements: dict[str, QCheckBox] = {}
        self._last_result: dict | None = None

        layout = QVBoxLayout(self)
        intro = QLabel(
            "This installer puts BATMAN in your own folder and works with no internet. "
            "Nothing outside that folder is touched, and nothing is deleted."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        self._target_label = QLabel(f"Install folder: {self._target}")
        self._target_label.setWordWrap(True)
        layout.addWidget(self._target_label)

        self._contents = QTextEdit(self)
        self._contents.setReadOnly(True)
        self._contents.setMinimumHeight(180)
        layout.addWidget(self._contents)

        self._agreement_host = QVBoxLayout()
        layout.addLayout(self._agreement_host)

        self._status = QLabel("")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)

        buttons = QHBoxLayout()
        self._install_button = QPushButton("INSTALL")
        self._install_button.clicked.connect(self.install)
        buttons.addWidget(self._install_button)
        self._update_button = QPushButton("UPDATE THIS COPY")
        self._update_button.clicked.connect(self.apply_update)
        buttons.addWidget(self._update_button)
        self._repair_button = QPushButton("REPAIR AN EXISTING COPY")
        self._repair_button.clicked.connect(self.repair)
        buttons.addWidget(self._repair_button)
        self._backup_button = QPushButton("BACK UP THIS COPY")
        self._backup_button.clicked.connect(self.back_up)
        buttons.addWidget(self._backup_button)
        self._restore_button = QPushButton("RESTORE THE LAST BACKUP")
        self._restore_button.clicked.connect(self.restore_backup)
        buttons.addWidget(self._restore_button)
        self._close_button = QPushButton("CLOSE")
        self._close_button.clicked.connect(self.accept)
        buttons.addWidget(self._close_button)
        layout.addLayout(buttons)

        self.refresh()

    # ---- what the window shows ------------------------------------------------

    def payload_manifest(self) -> dict:
        """The payload as a manifest, so the same rules apply here as everywhere else."""
        return installer.install_manifest.build(self._payload, version=self._version)

    def model_terms(self) -> list[dict]:
        return consent.terms_from_manifest(self.payload_manifest(), self._sources)

    def refresh(self) -> None:
        """Show what the payload holds and ask for whatever still needs an answer."""
        manifest = self.payload_manifest()
        lines = []
        total = 0
        for entry in manifest["files"]:
            total += entry["size"]
            lines.append(f"{entry['component']}: {entry['path']} ({entry['size'] / 1024:.0f} KB)")
        self._contents.setPlainText("\n".join(lines))
        notes = [f"{len(manifest['files'])} file(s), {total / (1024 ** 2):.1f} MB, "
                 f"version {self._version}."]
        installed = update.installed_version(self._target)
        if installed is not None and installed != self._version:
            notes.append(
                f"This folder holds version {installed}. UPDATE moves it to {self._version}; "
                "REPAIR only fixes it and keeps its version."
            )
        if update.journal_state(self._target) == "unfinished":
            notes.append("The last update did not finish. Run REPAIR before using this copy.")
        self._status.setText("\n".join(notes))
        self._update_button.setEnabled(installed is not None)
        self._backup_button.setEnabled(installed is not None)
        self._restore_button.setEnabled(self.latest_backup() is not None)
        # A refresh must not throw away an answer the user already gave.
        ticked = {sha for sha, box in self._agreements.items() if box.isChecked()}
        for checkbox in self._agreements.values():
            checkbox.setParent(None)
        self._agreements.clear()
        terms = self.model_terms()
        done = consent.accepted_hashes(self._target)
        for term in terms:
            box = QCheckBox(
                f"I accept {term['name']} ({term['size'] / (1024 ** 2):.0f} MB, "
                f"from {term['source']}, licence {term['licence']})"
            )
            box.setChecked(term["sha256"] in done or term["sha256"] in ticked)
            self._agreements[term["sha256"]] = box
            self._agreement_host.addWidget(box)
        self._install_button.setEnabled(self.ready())

    def ready(self) -> bool:
        """Every model the payload carries has been agreed to, or there are none."""
        if not self._agreements:
            return True
        return all(box.isChecked() for box in self._agreements.values())

    # ---- what the window does -------------------------------------------------

    def install(self) -> dict:
        """Record the agreements, then install. A refusal is shown, never swallowed."""
        installed = update.installed_version(self._target)
        if installed is not None and installed != self._version:
            self._last_result = {"ok": False, "reason": "the folder already holds another version"}
            self._audit("install", "refused", reason="another version is installed",
                        installed=installed, carried=self._version)
            self._status.setText(
                f"Nothing was installed: this folder already holds version {installed}. "
                f"Press UPDATE to move it to {self._version}, or REPAIR to fix it where it is."
            )
            return self._last_result
        terms = self.model_terms()
        accepted = [term for term in terms if self._agreements.get(term["sha256"]) is not None
                    and self._agreements[term["sha256"]].isChecked()]
        declined = [term for term in terms if term not in accepted]
        if terms:
            self._target.mkdir(parents=True, exist_ok=True)
            consent.record(self._target, accepted=accepted, declined=declined)
        try:
            result = installer.install(
                self._payload, self._target, version=self._version,
                acceptance={term["sha256"] for term in accepted},
            )
        except installer.InstallError as exc:
            self._last_result = {"ok": False, "reason": str(exc)}
            self._status.setText(f"Nothing was installed: {exc}")
            return self._last_result
        self._last_result = {"ok": True, **result}
        self._audit("install", "done", files_written=result["files_written"],
                    version=self._version)
        self.refresh()
        self._status.setText(
            f"Installed {result['files_written']} file(s) into {result['target']}."
        )
        return self._last_result

    def backups(self) -> list[Path]:
        """Every snapshot inside this install, newest first.

        The snapshot a restore takes of the state it replaces is not offered: it
        exists so nothing is lost, not so the next restore can undo the last one.
        """
        root = self._target / install_backup.OLD_FOLDER
        if not root.is_dir():
            return []
        found = []
        for path in root.rglob(install_backup.SNAPSHOT_NAME):
            if not path.is_file():
                continue
            try:
                record = install_backup.read(path.parent)
            except install_backup.BackupError:
                continue
            label = record.get("label") or ""
            if str(label).startswith("taken automatically"):
                continue
            found.append((str(record.get("created") or ""), path.parent))
        return [folder for _, folder in sorted(found, reverse=True)]

    def latest_backup(self) -> Path | None:
        found = self.backups()
        return found[0] if found else None

    def back_up(self) -> dict:
        """Take a full snapshot of the copy in this folder, inside old/ so it stays with it."""
        try:
            result = install_backup.create(self._target)
        except install_backup.BackupError as exc:
            self._last_result = {"ok": False, "reason": str(exc)}
            self._status.setText(f"Nothing was backed up: {exc}")
            return self._last_result
        self._last_result = {"ok": True, **result}
        self._audit("backup", "done", version=result["version"], files=result["files"],
                    destination=result["destination"])
        self.refresh()
        self._status.setText(
            f"Backed up {result['files']} file(s), {result['bytes'] / (1024 ** 2):.1f} MB, "
            f"version {result['version']} to {result['destination']}."
        )
        return self._last_result

    def restore_backup(self) -> dict:
        """Put the newest backup back, keeping the state it replaces."""
        snapshot = self.latest_backup()
        if snapshot is None:
            self._last_result = {"ok": False, "reason": "there is no backup in this folder"}
            self._status.setText(
                "Nothing was restored: there is no backup in this folder yet. "
                "Press BACK UP THIS COPY first."
            )
            return self._last_result
        try:
            result = install_backup.restore(snapshot, self._target)
        except install_backup.BackupError as exc:
            self._last_result = {"ok": False, "reason": str(exc)}
            self._status.setText(f"Nothing was restored: {exc}")
            return self._last_result
        self._last_result = {"ok": True, **result}
        self._audit("restore", "done", version=result["version"],
                    files_restored=result["files_restored"])
        self.refresh()
        message = (f"Restored {result['files_restored']} file(s) of version {result['version']} "
                   f"from {snapshot}.")
        if result["pre_restore"]:
            message += f" What it replaced is kept in {result['pre_restore']}."
        self._status.setText(message)
        return self._last_result

    def apply_update(self) -> dict:
        """Move an existing copy to the version this installer carries, keeping the old files."""
        current = update.installed_version(self._target)
        if current is None:
            self._last_result = {"ok": False, "reason": "there is no install in this folder yet"}
            self._status.setText(
                "Nothing was updated: there is no finished install in this folder yet. Press INSTALL."
            )
            return self._last_result
        try:
            result = update.update(self._target, self._payload, version=self._version)
        except (update.UpdateError, installer.InstallError) as exc:
            self._last_result = {"ok": False, "reason": str(exc)}
            self._status.setText(f"Nothing was updated: {exc}")
            return self._last_result
        self._last_result = {"ok": True, **result}
        self._audit("update", "noop" if result.get("noop") else "done",
                    from_version=current, to_version=result["version"],
                    files_written=result["files_written"])
        if result.get("noop"):
            message = f"Nothing to update: this copy is already version {current}."
        else:
            message = (
                f"Updated {current} to {result['version']}: {result['files_written']} file(s) written, "
                f"{len(result['kept'])} replaced file(s) kept in old/{current}."
            )
        self.refresh()
        self._status.setText(message)
        return self._last_result

    def repair(self) -> dict:
        """Repair the copy at the install folder from the same payload."""
        try:
            result = repair.repair(self._target, self._payload)
        except repair.RepairError as exc:
            self._last_result = {"ok": False, "reason": str(exc)}
            self._status.setText(f"Repair cannot run: {exc}")
            return self._last_result
        self._last_result = {"ok": True, **result}
        self._audit("repair", "done", restored=len(result["restored"]),
                    not_restored=len(result["not-restored"]))
        self._status.setText(
            f"Repair restored {len(result['restored'])} file(s); "
            f"{len(result['not-restored'])} reported. Report: {result['report']}"
        )
        return self._last_result

    # ---- the audit trail ------------------------------------------------------

    def audit_path(self) -> Path:
        return self._target / audit_log.LOG_NAME

    def _audit(self, action: str, outcome: str, **details) -> None:
        """Record who asked and who did it. A log that cannot be written is shown, never fatal."""
        if not self._target.is_dir():
            return
        try:
            audit_log.append(self.audit_path(), actor="user", executor="installer-window",
                             action=action, outcome=outcome, target=str(self._target),
                             details=details)
        except audit_log.AuditError as exc:
            self._status.setText(f"{self._status.text()}\nThe audit entry was not written: {exc}")

    def summary(self) -> str:
        """One line for the caller after the window closes."""
        if self._last_result is None:
            return "Nothing was done."
        if not self._last_result.get("ok"):
            return f"Failed: {self._last_result.get('reason', 'unknown')}"
        if "files_restored" in self._last_result:
            return f"Restored version {self._last_result['version']}."
        if "snapshot" in self._last_result:
            return f"Backed up version {self._last_result['version']}."
        if "journal" in self._last_result:
            if self._last_result.get("noop"):
                return f"Already version {self._last_result['version']}; nothing to update."
            return f"Updated to {self._last_result['version']}."
        if "files_written" in self._last_result:
            return f"Installed into {self._last_result['target']}."
        return f"Repaired {len(self._last_result.get('restored', []))} file(s)."
