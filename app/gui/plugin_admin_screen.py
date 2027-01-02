"""Installing, switching on, switching off and taking out plugins - from the interface.

`core.plugin_manager` could do all of it and never deleted anything: a removed plugin's folder goes
to `old/` and its data stays where it is. No screen could reach any of that, so the app could only
show what happened to be in the plugins folder.

This is that screen. It works on the same folder the app loads plugins from, so a plugin installed
here is a plugin the app will load, and it says plainly when a change needs the app restarted -
a switch that looks on and does nothing until the next launch would be exactly the kind of silent
lie this project keeps fixing.

Nothing is deleted: remove moves the folder into `old/` and the screen says where it went.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel,
                             QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from core import plugin_manager, plugin_sdk
from core.i18n import current as ui_language
from core.i18n import t

from gui.bidi import align_text_box


class PluginAdminScreen(QDialog):
    """The installed plugins, what state each is in, and the four things that can be done."""

    def __init__(self, state_dir=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("plugin_admin.title"))
        if ui_language() == "ar":
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumWidth(600)
        if state_dir is None:
            from core import paths
            state_dir = paths.app_dir()
        self.state_dir = state_dir

        self._layout = QVBoxLayout(self)
        self._note = QLabel("")
        self._note.setWordWrap(True)
        self._layout.addWidget(self._note)
        self._body = QWidget()
        self._rows = QVBoxLayout(self._body)
        self._layout.addWidget(self._body)
        self._log = QPlainTextEdit()
        align_text_box(self._log)
        self._log.setReadOnly(True)
        self._log.setMaximumHeight(110)
        self._log.setAccessibleName(t("plugin_admin.result_accessible"))
        self._layout.addWidget(self._log)

        new_btn = QPushButton(t("plugin_admin.template"))
        new_btn.setAccessibleName(t("plugin_admin.template_accessible"))
        new_btn.setAccessibleDescription(t("plugin_admin.template_description"))
        new_btn.clicked.connect(self._new_template_from_dialog)
        self._layout.addWidget(new_btn)

        install_btn = QPushButton(t("plugin_admin.install"))
        install_btn.setAccessibleName(t("plugin_admin.install_accessible"))
        install_btn.setAccessibleDescription(t("plugin_admin.install_description"))
        install_btn.clicked.connect(self._install)
        self._layout.addWidget(install_btn)

        close_btn = QPushButton(t("plugin_admin.close"))
        close_btn.clicked.connect(self.close)
        self._layout.addWidget(close_btn)

        self.refresh()

    # -- reading ------------------------------------------------------------

    def refresh(self) -> dict:
        """Redraw the list from the registry, which is the truth about every plugin."""
        while self._rows.count():
            item = self._rows.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        try:
            entries = plugin_manager.installed(self.state_dir)
        except plugin_manager.PluginManagerError as exc:
            self._note.setText(t("plugin_admin.unreadable"))
            self._log.setPlainText(str(exc))
            return {"ok": False, "error": str(exc)}
        if not entries:
            empty = QLabel(t("plugin_admin.none"))
            empty.setWordWrap(True)
            self._rows.addWidget(empty)
        for entry in entries:
            self._rows.addWidget(self._row(entry))
        self._note.setText(t("plugin_admin.note"))
        return {"ok": True, "count": len(entries)}

    def _row(self, entry: dict) -> QWidget:
        holder = QWidget()
        line = QHBoxLayout(holder)
        line.setContentsMargins(0, 2, 0, 2)
        state = t("plugin_admin.on") if entry.get("enabled") else t("plugin_admin.off")
        if entry.get("moved_to"):
            state = t("plugin_admin.removed")
        label = QLabel(f"<b>{entry['name']}</b> {entry.get('version', '')} — {state}")
        label.setWordWrap(True)
        label.setAccessibleName(t("plugin_admin.row", name=entry["name"]))
        granted = ", ".join(entry.get("granted") or [])
        label.setToolTip(t("plugin_admin.tooltip_granted", names=granted) if granted
                         else t("plugin_admin.tooltip_granted_none"))
        line.addWidget(label, 1)
        allowed = plugin_manager.actions_for(entry)
        for name, label_text in (("enable", t("plugin_admin.enable")),
                                 ("disable", t("plugin_admin.disable")),
                                 ("remove", t("plugin_admin.remove"))):
            button = QPushButton(label_text)
            button.setEnabled(allowed[name]["allowed"])
            button.setToolTip(allowed[name]["reason"] or f"{name} {entry['name']}")
            button.setAccessibleName(t("plugin_admin.action_accessible", action=label_text,
                                        name=entry["name"]))
            button.clicked.connect(lambda _=False, n=name, p=entry["name"]: self._act(n, p))
            line.addWidget(button)
        return holder

    # -- changing -----------------------------------------------------------

    def _act(self, action: str, name: str) -> None:
        try:
            if action == "enable":
                plugin_manager.enable(self.state_dir, name)
            elif action == "disable":
                plugin_manager.disable(self.state_dir, name)
            else:
                result = plugin_manager.remove(self.state_dir, name)
                moved = result.get("moved_to") or ""
                self._log.setPlainText(f"{t('plugin_admin.moved')}: {moved}")
        except plugin_manager.PluginManagerError as exc:
            self._log.setPlainText(f"{t('plugin_admin.refused')}: {exc}")
        else:
            if action != "remove":
                self._log.setPlainText(f"{t('plugin_admin.done')} — {t('plugin_admin.restart')}")
        self.refresh()

    def _new_template_from_dialog(self) -> dict:
        """Ask where and what to call it, then write a template that already validates."""
        parent = QFileDialog.getExistingDirectory(self, "Where should the plugin folder go?")
        if not parent:
            return {"ok": False, "cancelled": True}
        name, accepted = QInputDialog.getText(self, "Plugin name",
                                              "A snake_case name, unique among your plugins:")
        if not accepted or not str(name).strip():
            return {"ok": False, "cancelled": True}
        return self.new_template(parent, str(name).strip())

    def new_template(self, parent_folder, name: str, description: str = "") -> dict:
        """Write the template, install it switched off, and say where it landed.

        The template comes from core.plugin_sdk, which validates what it writes, so a plugin made
        here is a plugin the app can load. It is installed switched off: nothing starts running
        because a file was created.
        """
        from pathlib import Path

        folder = Path(parent_folder) / name
        try:
            manifest = plugin_sdk.scaffold(
                folder, name=name,
                description=description or f"A plugin called {name}, made from the template.")
            entry = plugin_manager.install(self.state_dir, folder)
        except (plugin_sdk.PluginError, plugin_manager.PluginManagerError) as exc:
            self._log.setPlainText(f"{t('plugin_admin.refused')}: {exc}")
            self.refresh()
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            self._log.setPlainText(f"{t('plugin_admin.refused')}: {exc}")
            self.refresh()
            return {"ok": False, "error": str(exc)}
        self._log.setPlainText(
            f"{t('plugin_admin.installed')}: {entry['name']} {entry['version']} — "
            f"{t('plugin_admin.restart')}. The template is in {folder}.")
        self.refresh()
        return {"ok": True, "folder": str(folder), "name": entry["name"],
                "version": entry["version"], "manifest": manifest}

    def _install(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, t("plugin_admin.install_title"))
        if not folder:
            return
        try:
            entry = plugin_manager.install(self.state_dir, folder)
        except Exception as exc:                        # noqa: BLE001 — the screen says why
            self._log.setPlainText(f"{t('plugin_admin.refused')}: {exc}")
            return
        self._log.setPlainText(f"{t('plugin_admin.installed')}: {entry['name']} "
                               f"{entry['version']} — {t('plugin_admin.restart')}")
        self.refresh()
