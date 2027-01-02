"""The screen that carries on where the person left off, without losing either side's work.

`core.continuity` already merges two devices and refuses to overwrite: anything both sides
changed comes back as a conflict, and settling one keeps the version that was not chosen.
What was missing was a place to see that. This screen is that place:

* it shows the merge it was given, record by record, and says which side each one came from;
* a conflict is settled by the person, by choosing a side by name, and the other version is
  kept (the module that owns the rule decides that, not this screen);
* it shows where the person was on the other device, when it knows;
* nothing syncs and nothing is written from here: the states come in already read, and this
  screen only shows them and settles what a person picks.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
                             QWidget)

from core import continuity
from core.i18n import current as ui_language
from core.i18n import t

def default_folder():
    """Where a sync leaves the two sides: one file per device, nothing else."""
    from pathlib import Path
    import os
    base = os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
    return Path(base) / "batman" / "continuity"


def _state_from(path, device_id, device_name):
    """One side, read from its file. A missing or broken file is an empty side, not a crash."""
    import json
    from pathlib import Path
    try:
        body = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        body = {}
    device = continuity.Device(str(body.get("device_id") or device_id),
                              str(body.get("device_name") or device_name))
    state = continuity.State(device)
    for item in body.get("records") or []:
        state.put(continuity.Record(id=str(item["id"]), revision=int(item["revision"]),
                                    payload=str(item.get("payload") or ""),
                                    updated_at=float(item.get("updated_at") or 0),
                                    deleted=bool(item.get("deleted"))))
    for identifier, revision in (body.get("agreed") or {}).items():
        state.agreed[identifier] = int(revision)
    return state


def default_states(folder=None):
    """This device's side and the other device's side, as the sync last left them."""
    place = folder or default_folder()
    return (_state_from(place / "local.json", "this", "This device"),
            _state_from(place / "other.json", "other", "Another device"))


#: What each way of merging is called, in the interface language. A word the module adds later is
#: shown as it came, so a new case is visible instead of blank.
HOW_WORDS = {
    continuity.MERGED: "continuity.how.merged",
    continuity.UNCHANGED: "continuity.how.unchanged",
}


def _how_word(how: str) -> str:
    key = HOW_WORDS.get(how)
    return t(key) if key else how


def page(local, remote, settled=None) -> dict:
    """The screen as data: the merge, the conflicts with both sides, and where the person was."""
    answer = continuity.merge(local, remote)
    place = continuity.resume([local, remote])
    names = {local.device.id: local.device.name, remote.device.id: remote.device.name}
    rows = []
    for item in answer["merged"]:
        rows.append({"id": item["id"], "how": item["how"], "from": item["from"],
                     "revision": item["revision"],
                     "line": t("continuity.row", id=item["id"], how=_how_word(item["how"]),
                                from_=item["from"])})
    conflicts = []
    for conflict in answer["conflicts"]:
        local_name = names.get(conflict["local"]["device"], conflict["local"]["device"])
        remote_name = names.get(conflict["remote"]["device"], conflict["remote"]["device"])
        conflicts.append({"id": conflict["id"],
                          "local": dict(conflict["local"], name=local_name),
                          "remote": dict(conflict["remote"], name=remote_name),
                          "line": t("continuity.conflict_line", id=conflict["id"],
                                             local=local_name,
                                             local_text=conflict["local"]["payload"],
                                             remote=remote_name,
                                             remote_text=conflict["remote"]["payload"])})
    return {"rows": rows, "conflicts": conflicts, "clean": answer["clean"],
            "kept": len(answer["kept"]),
            "where": place,
            "line": (t("continuity.clean") if answer["clean"]
                     else t("continuity.to_settle", count=len(conflicts)))}


class ContinuityScreen(QDialog):
    """Two devices, the merge, and one choice per conflict."""

    def __init__(self, local, remote, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("continuity.title"))
        if ui_language() == "ar":
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumWidth(760)
        self.local = local
        self.remote = remote
        self.settled = []
        # The screen is a short block of text and a few buttons. A window bigger than that block
        # would leave it stuck to the top edge with a black hole underneath, which reads as a
        # screen that failed to draw rather than one with little to say - so the block sits in the
        # middle of the window and the empty space is split above and below it.
        self._layout = QVBoxLayout(self)
        self._layout.addStretch(1)
        self.content = QWidget(self)
        self._content_layout = QVBoxLayout(self.content)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(10)
        self._layout.addWidget(self.content)
        self._layout.addStretch(1)
        self.headline = QLabel("", self.content)
        self.headline.setWordWrap(True)
        self._content_layout.addWidget(self.headline)
        self.where_label = QLabel("", self.content)
        self.where_label.setWordWrap(True)
        self._content_layout.addWidget(self.where_label)
        self.rows_box = QVBoxLayout()
        self._content_layout.addLayout(self.rows_box)
        self.conflicts_box = QVBoxLayout()
        self._content_layout.addLayout(self.conflicts_box)
        self.status = QLabel("", self.content)
        self._content_layout.addWidget(self.status)
        self.conflict_widgets = []
        self.row_labels = []
        self.refresh()

    def data(self) -> dict:
        return page(self.local, self.remote)

    def refresh(self) -> None:
        while self.rows_box.count():
            item = self.rows_box.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        while self.conflicts_box.count():
            item = self.conflicts_box.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        answer = self.data()
        self.headline.setText(answer["line"])
        place = answer["where"]
        self.where_label.setText(
            t("continuity.where", id=place["id"], device=place["device"]) if place
            else t("continuity.no_open_work"))
        self.row_labels = []
        for row in answer["rows"]:
            label = QLabel(row["line"], self)
            label.setWordWrap(True)
            if ui_language() == "ar":
                label.setAlignment(Qt.AlignmentFlag.AlignRight)
            self.rows_box.addWidget(label)
            self.row_labels.append(label)
        self.conflict_widgets = []
        for conflict in answer["conflicts"]:
            holder = QLabel(conflict["line"], self)
            holder.setWordWrap(True)
            if ui_language() == "ar":
                # A sentence that starts with a device name is laid out left to right by Qt, so
                # the Arabic screen would have some lines flush right and some flush left.
                holder.setAlignment(Qt.AlignmentFlag.AlignRight)
            self.conflicts_box.addWidget(holder)
            self.conflicts_box.addSpacing(4)
            buttons = QHBoxLayout()
            pair = {}
            for side in ("local", "remote"):
                who = str(conflict[side].get("name") or conflict[side]["device"]).upper()
                button = QPushButton(t("continuity.keep", name=who), self)
                button.setObjectName("keep_%s_%s" % (conflict["id"], side))
                button.clicked.connect(
                    lambda _=False, c=conflict, s=side: self.settle(c, s))
                buttons.addWidget(button)
                pair[side] = button
            self.conflicts_box.addLayout(buttons)
            self.conflicts_box.addSpacing(8)
            self.conflict_widgets.append({"label": holder, "buttons": pair, "conflict": conflict})
        return None

    def settle(self, conflict: dict, side: str) -> dict:
        """Settle one conflict the way the person asked, and say what was kept."""
        try:
            record = continuity.settle(conflict, choice=side, by_person=True)
        except continuity.ContinuityError as exc:
            self.status.setText(str(exc))
            return {"settled": False, "reason": str(exc)}
        other = "remote" if side == "local" else "local"
        self.settled.append({"id": conflict["id"], "kept": side,
                             "also_kept": conflict[other]["payload"]})
        self.status.setText(t("continuity.settled", id=conflict["id"],
                                             kept=conflict[side].get("name") or conflict[side]["device"],
                                             other=conflict[other].get("name") or conflict[other]["device"]))
        return {"settled": True, "record": record, "also_kept": conflict[other]["payload"]}
