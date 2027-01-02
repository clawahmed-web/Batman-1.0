"""Wake the computer from here, and say plainly that "sent" is not "woke".

`core.cloud` has sent a magic packet for a while — normalise_mac, magic_packet, wake_configured and
send_wake — and no screen ever reached it, so the matrix row stayed open on exactly that. This is
the screen: which route is set up, what will leave the machine, the real answer from the send, and
the one thing a magic packet cannot tell you.

A magic packet is sent into the dark. Nothing acknowledges it: no reply comes back, and the send
succeeds whether the computer is plugged in, awake, or unplugged. So the screen never says the
computer woke. It says what was sent, and that proof is the computer checking in afterwards.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from PyQt6.QtCore import Qt

from core import cloud, i18n
from core.i18n import t
from gui.bidi import isolate, isolate_all

#: The caveat under the button, by key like every other sentence on this screen.
_NOT_PROOF = "wake.not_proof"


class WakeScreen(QDialog):
    """Which wake route is set up, and what pressing the button actually sent."""

    def __init__(self, config=None, sender=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle(t("wake.title"))
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if i18n.current() == "ar"
                                else Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(540)
        self._config = config
        self._sender = sender                     # a test never opens a socket
        layout = QVBoxLayout(self)

        self._route = QLabel("")
        self._route.setWordWrap(True)
        self._route.setAccessibleName(t("wake.route_accessible"))
        layout.addWidget(self._route)

        self._wake = QPushButton(t("wake.do"))
        self._wake.setAccessibleName(t("wake.do_accessible"))
        self._wake.setAccessibleDescription(t("wake.do_description"))
        self._wake.clicked.connect(self.wake)
        layout.addWidget(self._wake)

        self._result = QLabel("")
        self._result.setWordWrap(True)
        self._result.setAccessibleName(t("wake.result_accessible"))
        layout.addWidget(self._result)

        self._caveat = QLabel(t(_NOT_PROOF))
        self._caveat.setWordWrap(True)
        layout.addWidget(self._caveat)

        close_btn = QPushButton(t("wake.close"))
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        self.refresh()

    def settings(self) -> dict:
        """The saved config, read now rather than remembered from when the window opened."""
        cfg = self._config
        if callable(cfg):
            cfg = cfg()
        if cfg is None:
            from gui.theme import _read_full_config
            cfg = _read_full_config()
        return cfg or {}

    def route_line(self, cfg: dict) -> str:
        """What is set up, in the words the user can check, and why when nothing is."""
        url = str(cfg.get("wake_url") or "").strip()
        if url:
            # The URL may carry a token; say where it points, never the whole address.
            return t("wake.route_url")
        mac = str(cfg.get("wake_mac") or "").strip()
        host = str(cfg.get("wake_host") or "").strip()
        if mac and host:
            try:
                shown = cloud.normalise_mac(mac)
            except ValueError as exc:
                return t("wake.route_mac_bad", error=isolate(exc))
            try:
                port = int(cfg.get("wake_port") or 9)
            except (TypeError, ValueError):
                port = 9
            return t("wake.route_mac", mac=isolate(shown), host=isolate(host), port=port,
                     also=t("wake.route_also9") if port == 7 else "")
        return t("wake.route_none")

    def refresh(self) -> str:
        line = self.route_line(self.settings())
        self._route.setText(line)
        return line

    def wake(self) -> str:
        """Send by the configured route and show what came back, including a refusal.

        What comes back is a key, not a sentence: the words are the screen's own, in the language
        the user chose, and only the values inside them (a code, a host, the ports) stay as they are.
        """
        cfg = self.settings()
        try:
            if self._sender is not None:
                answer = self._sender(cfg)
            else:
                answer = cloud.wake_outcome(cfg)
        except cloud.WakeRefused as refusal:
            text = t(refusal.key, **refusal.values)
            self._result.setText(text)
            return text
        except Exception as exc:                      # noqa: BLE001 — the screen says why
            text = t("wake.not_sent", error=isolate(exc))
            self._result.setText(text)
            return text
        if isinstance(answer, tuple) and len(answer) == 2 and isinstance(answer[0], str):
            key, values = answer
            text = t(key, **isolate_all(values))
        else:
            # A sender of our own that answered with a sentence instead of a key. The screen has no
            # words of its own for that, and showing the sentence would put English in an Arabic
            # screen, so it says so and shows nothing else.
            text = t("wake.refused_unknown_answer")
        self._result.setText(text)
        return text
