"""The real sources the status board is built from, and nothing invented for the gaps.

``core.status_board`` can say what the app, the assistants, the devices and the machine are doing,
but it needs the sources handed to it and no screen ever did. This is that handing: each section
asks the module that owns the fact, and a section whose module is not there is passed on as a
reason rather than a zero.

The rule the board is held to is kept here too: a source that fails says why, and a section with no
source at all is named as missing instead of shown as an empty list. A board that looks healthy
because nothing answered is worse than no board.
"""
from __future__ import annotations

from core import status_board


def _assistants():
    from core.assistant_profiles import initialize_profiles
    profiles = list(initialize_profiles())
    return {"count": len(profiles),
            "active": next((p.display_name for p in profiles if getattr(p, "active", False)), "")}


def _models():
    from core.llm_client import get_llm_settings, get_llm_provider
    url, model = get_llm_settings()
    return {"model": model, "provider": get_llm_provider(), "url": url}


def _resources():
    import psutil
    memory = psutil.virtual_memory()
    return {"cpu_percent": psutil.cpu_percent(interval=None),
            "memory_used_mb": round((memory.total - memory.available) / (1024 ** 2), 1),
            "memory_total_mb": round(memory.total / (1024 ** 2), 1)}


def _devices(reader=None):
    """Every device the app knows about, from the module that owns that fact."""
    from core import device_registry
    body = (reader or device_registry.report)()
    if not isinstance(body, dict) or "count" not in body:
        raise RuntimeError("the device registry did not report a count")
    return body


def _offline(checker=None):
    """Whether the network is there right now - by trying, not by assuming.

    The board asks the same module the OFFLINE screen asks. The attempt is short (1.5 s) because
    this runs behind a button, and the three answers stay apart: online, offline, and a check that
    could not run at all.
    """
    from core import connectivity
    attempt = checker or (lambda: connectivity.check(1.5))
    result = attempt()
    state = result.get("state")
    if state not in (connectivity.ONLINE, connectivity.OFFLINE, connectivity.UNKNOWN):
        raise RuntimeError(f"the connectivity check answered {state!r}")
    return {"state": state, "tried": result.get("tried", ""),
            "detail": result.get("detail", "") or ""}


def _queue(path=None):
    """What the offline queue is holding, read from the queue file the app would use."""
    from core import offline_queue, paths
    queue = offline_queue.OfflineQueue(path or paths.data("offline_queue.json"))
    waiting = len(queue.waiting())
    parked = len(queue.parked())
    body = {"waiting": waiting, "parked": parked}
    if not queue.path.is_file():
        body["note"] = "nothing has queued a task yet"
    return body


#: Which module answers for each section. A section missing from here is reported as missing,
#: with the reason, by core.status_board - never as an empty section.
SOURCES = {"assistants": _assistants, "devices": _devices, "models": _models,
           "resources": _resources, "offline": _offline, "queue": _queue}


def collect() -> dict:
    """Every source that exists, handed on as itself.

    core.status_board calls each one and turns a source that raises into ``unknown`` with the
    reason, so nothing is caught twice and a section that fails never blanks the board.
    """
    return dict(SOURCES)


def read(collector=None) -> dict:
    """Read the board once. ``collector`` is a test's stand-in for the real sources."""
    sources = collector() if collector is not None else collect()
    body = status_board.board(sources)
    return {"board": body, "summary": status_board.summary(body)}


def board() -> dict:
    """The board, built from the real sources, with its one-line summary."""
    body = status_board.board(collect())
    return {"board": body, "summary": status_board.summary(body)}
