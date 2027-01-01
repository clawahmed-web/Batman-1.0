"""Whether this machine can reach the network right now - by trying, not by guessing.

The offline report needs one answer before it can say what works: is there a connection. Guessing
it is the fault the whole offline design exists to avoid, so this opens a real TCP connection to a
named host with a short timeout and reports what happened.

Three answers, and they are kept apart on purpose: ``online`` (the connection opened), ``offline``
(the attempt failed), and ``unknown`` (the check itself could not run). A failed attempt is a
measurement; a check that never ran is not, and the screen says which it is.
"""
from __future__ import annotations

import socket

#: A well-known host and port. Nothing is sent: the connection is opened and closed.
PROBE_HOST = "1.1.1.1"
PROBE_PORT = 443
DEFAULT_TIMEOUT = 2.0

ONLINE = "online"
OFFLINE = "offline"
UNKNOWN = "unknown"


def check(timeout: float = DEFAULT_TIMEOUT, *, host: str = PROBE_HOST,
          port: int = PROBE_PORT) -> dict:
    """Try to open one connection, and say what that showed."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
    except OSError as exc:
        return {"state": OFFLINE, "online": False,
                "detail": f"{type(exc).__name__}: {exc}"[:200],
                "tried": f"{host}:{port}"}
    except Exception as exc:                            # noqa: BLE001 — a check that could not run
        return {"state": UNKNOWN, "online": False, "detail": str(exc)[:200],
                "tried": f"{host}:{port}"}
    return {"state": ONLINE, "online": True, "detail": "", "tried": f"{host}:{port}"}
