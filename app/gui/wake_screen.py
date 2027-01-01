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

from core import cloud

_NOT_PROOF = ("A magic packet is never answered, so a send that works is not proof the computer "
              "woke. The proof is the computer checking in afterwards.")


class WakeScreen(QDialog):
    """Which wake route is set up, and what pressing the button actually sent."""

    def __init__(self, config=None, sender=None, parent=None):
        super().__init__(parent)
        from gui.dialog_theme import dark_sheet
        self.setStyleSheet(dark_sheet())
        self.setWindowTitle("WAKE THE COMPUTER")
        self.setMinimumWidth(540)
        self._config = config
        self._sender = sender                     # a test never opens a socket
        layout = QVBoxLayout(self)

        self._route = QLabel("")
        self._route.setWordWrap(True)
        self._route.setAccessibleName("How this machine would be woken")
        layout.addWidget(self._route)

        self._wake = QPushButton("WAKE IT")
        self._wake.setAccessibleName("Send the wake packet")
        self._wake.setAccessibleDescription(
            "Sends the magic packet by the route shown above. It cannot confirm the computer woke.")
        self._wake.clicked.connect(self.wake)
        layout.addWidget(self._wake)

        self._result = QLabel("")
        self._result.setWordWrap(True)
        self._result.setAccessibleName("What the send answered")
        layout.addWidget(self._result)

        self._caveat = QLabel(_NOT_PROOF)
        self._caveat.setWordWrap(True)
        layout.addWidget(self._caveat)

        close_btn = QPushButton("CLOSE")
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
            return ("Route: the wake URL saved on this machine. It is called with a plain request; "
                    "the address itself is not shown here because it can carry a token.")
        mac = str(cfg.get("wake_mac") or "").strip()
        host = str(cfg.get("wake_host") or "").strip()
        if mac and host:
            try:
                shown = cloud.normalise_mac(mac)
            except ValueError as exc:
                return f"Route: set up, but the saved MAC is not usable — {exc}"
            try:
                port = int(cfg.get("wake_port") or 9)
            except (TypeError, ValueError):
                port = 9
            return (f"Route: magic packet to {shown} at {host}, UDP {port}"
                    f"{' and 9' if port == 7 else ''}.")
        return ("Route: not set up. There is no wake URL and no MAC address with an address to send "
                "to, so there is nothing to send. Set them at the computer: settings → CLOUD AGENT.")

    def refresh(self) -> str:
        line = self.route_line(self.settings())
        self._route.setText(line)
        return line

    def wake(self) -> str:
        """Send by the configured route and show what came back, including a refusal."""
        cfg = self.settings()
        try:
            if self._sender is not None:
                answer = self._sender(cfg)
            else:
                answer = cloud.send_wake(cfg)
        except Exception as exc:                      # noqa: BLE001 — the screen says why
            text = f"Not sent: {exc}"
            self._result.setText(text)
            return text
        text = f"Sent: {answer}"
        self._result.setText(text)
        return text
