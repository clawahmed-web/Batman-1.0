"""Testable one-shot coordinator for graceful runtime shutdown."""
from __future__ import annotations

import asyncio


class ShutdownSignal(Exception):
    """Raised inside the session TaskGroup to unwind it on user shutdown."""


def is_shutdown_signal(exc: BaseException) -> bool:
    """Find the shutdown signal even when nested TaskGroups wrap it."""
    if isinstance(exc, ShutdownSignal):
        return True
    if isinstance(exc, BaseExceptionGroup):
        return any(is_shutdown_signal(child) for child in exc.exceptions)
    return False


class ShutdownCoordinator:
    """Own the one-shot request and async wake-up used by a runtime session.

    All methods except the awaited watcher are called on the session event loop.
    The coordinator is intentionally process-local and is bound once per run.
    """

    def __init__(self) -> None:
        self._event: asyncio.Event | None = None
        self._started = False

    def bind(self) -> None:
        """Create the event on the event loop that owns the assistant session."""
        self._event = asyncio.Event()

    def begin(self) -> bool:
        """Claim the single shutdown sequence; return False for duplicate calls."""
        if self._started:
            return False
        self._started = True
        return True

    def signal(self) -> bool:
        """Wake the TaskGroup watcher after goodbye and summary have completed."""
        if self._event is None:
            return False
        self._event.set()
        return True

    async def wait(self) -> None:
        """Wait for the request and raise the TaskGroup-unwinding signal."""
        if self._event is None:
            raise RuntimeError("shutdown coordinator is not bound to a runtime loop")
        await self._event.wait()
        raise ShutdownSignal()
