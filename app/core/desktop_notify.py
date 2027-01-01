"""A notice on the desktop, or a plain statement that this machine cannot show one.

The notifier names four channels and only one of them had a sink, so a desktop notice was reported
as missing rather than shown. This is the sink: it tries the backends the app already depends on,
in order, and says which one worked.

The rule here is the same one the rest of the app keeps: nothing is claimed that did not happen. A
machine with no usable backend returns ``shown: False`` with the reason - it does not pretend to
have notified anybody, and it does not raise into the caller's clock tick.

Windows is where the app runs for Ahmed; plyer and win10toast are both already used by the reminder
tool, so this asks for the same two rather than adding a dependency.
"""
from __future__ import annotations

import sys

APP_TITLE = "BATMAN"
TIMEOUT_SECONDS = 10


class Unavailable(RuntimeError):
    """No backend on this machine can show a desktop notice."""


def _plyer():
    from plyer import notification
    return lambda title, text: notification.notify(title=title, message=text,
                                                   timeout=TIMEOUT_SECONDS)


def _win10toast():
    from win10toast import ToastNotifier
    toast = ToastNotifier()
    return lambda title, text: toast.show_toast(title, text, duration=TIMEOUT_SECONDS,
                                                threaded=False)


_BACKENDS = (("plyer", _plyer), ("win10toast", _win10toast))


def available() -> tuple:
    """(True, backend name) when a notice can be shown here, else (False, the reason)."""
    reasons = []
    for name, build in _BACKENDS:
        try:
            build()
        except Exception as exc:                        # noqa: BLE001 — a missing backend is data
            reasons.append(f"{name}: {type(exc).__name__}")
            continue
        return True, name
    return False, (f"no desktop notification backend on {sys.platform} (" + "; ".join(reasons) + ")")


def show(text: str, *, title: str = APP_TITLE) -> dict:
    """Show one notice, and say whether it was shown and by which backend."""
    body = str(text or "").strip()
    if not body:
        return {"shown": False, "backend": "", "reason": "there is nothing to show"}
    reasons = []
    for name, build in _BACKENDS:
        try:
            send = build()
        except Exception as exc:                        # noqa: BLE001 — try the next backend
            reasons.append(f"{name}: {type(exc).__name__}")
            continue
        try:
            send(title, body)
        except Exception as exc:                        # noqa: BLE001 — a backend that fails is data
            reasons.append(f"{name}: {type(exc).__name__}: {exc}"[:200])
            continue
        return {"shown": True, "backend": name, "reason": ""}
    return {"shown": False, "backend": "", "reason": "; ".join(reasons) or "no backend answered"}
