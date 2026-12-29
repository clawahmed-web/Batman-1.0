"""The installer window: what will be written, what it needs you to agree to, and Repair.

The window does not decide anything on its own. It shows the payload the installer
carries, asks for the model agreements the plan requires, installs into the per-user
folder, and can run the repair on an existing copy - all through the modules that
already hold the rules (``core.installer``, ``core.installer_consent``,
``core.installer_repair``).

Every action reports its outcome in the window itself, including the ones that
changed nothing, so a silent failure cannot look like success.
"""
from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QTextEdit, QVBoxLayout,
)

from core import installer, installer_consent as consent, installer_repair as repair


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
        self._repair_button = QPushButton("REPAIR AN EXISTING COPY")
        self._repair_button.clicked.connect(self.repair)
        buttons.addWidget(self._repair_button)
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
        self._status.setText(
            f"{len(manifest['files'])} file(s), {total / (1024 ** 2):.1f} MB, version {self._version}."
        )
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
        self._status.setText(
            f"Installed {result['files_written']} file(s) into {result['target']}."
        )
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
        self._status.setText(
            f"Repair restored {len(result['restored'])} file(s); "
            f"{len(result['not-restored'])} reported. Report: {result['report']}"
        )
        return self._last_result

    def summary(self) -> str:
        """One line for the caller after the window closes."""
        if self._last_result is None:
            return "Nothing was done."
        if not self._last_result.get("ok"):
            return f"Failed: {self._last_result.get('reason', 'unknown')}"
        if "files_written" in self._last_result:
            return f"Installed into {self._last_result['target']}."
        return f"Repaired {len(self._last_result.get('restored', []))} file(s)."
