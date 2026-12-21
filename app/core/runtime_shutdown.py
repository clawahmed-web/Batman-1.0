"""Testable one-shot coordinator for graceful runtime shutdown."""
from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any


class ShutdownSignal(Exception):
    """Raised inside the session TaskGroup to unwind it on user shutdown."""


def is_shutdown_signal(exc: BaseException) -> bool:
    """Find the shutdown signal even when nested TaskGroups wrap it."""
    if isinstance(exc, ShutdownSignal):
        return True
    if isinstance(exc, BaseExceptionGroup):
        # A TaskGroup can report several failures together. Treat the group as
        # a normal shutdown only when every leaf is the shutdown signal; never
        # hide a real sibling failure just because shutdown was also requested.
        return bool(exc.exceptions) and all(
            is_shutdown_signal(child) for child in exc.exceptions
        )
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


async def wait_or_shutdown(coordinator: ShutdownCoordinator, timeout: float) -> bool:
    """Wait up to timeout seconds; propagate ShutdownSignal when requested.

    Used while the supervisor is between provider sessions, where no
    session-scoped TaskGroup watcher exists to observe a close request.
    """
    try:
        await asyncio.wait_for(coordinator.wait(), timeout=max(0.0, float(timeout)))
    except asyncio.TimeoutError:
        return False
    return True


def run_runtime(
    coroutine_factory: Callable[[], Coroutine[Any, Any, object]],
    on_shutdown: Callable[[], None],
) -> None:
    """Run the assistant loop and notify the UI only after asyncio has unwound.

    asyncio.run does not return/raise until its tasks, async context managers,
    and loop shutdown have completed. Only the dedicated shutdown signal is
    converted into a normal UI-quit callback; unrelated failures still escape.
    """
    try:
        asyncio.run(coroutine_factory())
    except BaseException as exc:
        if not is_shutdown_signal(exc):
            raise
        on_shutdown()


def run_cleanup_steps(
    *steps: Callable[[], object],
    on_error: Callable[[Exception], None] | None = None,
) -> bool:
    """Run every cleanup step and report failure if any step fails.

    A failed audio/service cleanup must not be hidden by a later successful
    worker shutdown: the caller must keep the UI alive and allow a retry.
    """
    succeeded = True
    for step in steps:
        try:
            if step() is False:
                succeeded = False
        except Exception as exc:
            succeeded = False
            if on_error is not None:
                on_error(exc)
    return succeeded


def run_shutdown_gate(
    finish: Callable[[], bool],
    wait_for_retry: Callable[[], bool],
    on_error: Callable[[Exception], None] | None = None,
) -> bool:
    """Do not permit process exit until all owned runtime resources are stopped.

    A failed or raising finish attempt leaves the UI alive and asks for an
    explicit retry. A bounded join timeout is not permission to force-kill
    workers that still own resources.
    """
    while True:
        try:
            if finish():
                return True
        except Exception as exc:
            if on_error is not None:
                on_error(exc)
        if not wait_for_retry():
            return False


async def complete_shutdown_sequence(
    coordinator: ShutdownCoordinator,
    goodbye: Callable[[], Coroutine[Any, Any, object]],
    wrap_up: Callable[[], Coroutine[Any, Any, object]],
    on_error: Callable[[BaseException], None] | None = None,
) -> None:
    """Run independent shutdown side effects and always wake the runtime.

    A failure or self-cancellation in either side effect must not strand the
    TaskGroup watcher. Cancellation of this coordinator task is propagated,
    but only after the shutdown signal has been delivered.
    """
    try:
        results = await asyncio.gather(
            goodbye(), wrap_up(), return_exceptions=True
        )
        if on_error is not None:
            for result in results:
                if isinstance(result, BaseException):
                    try:
                        on_error(result)
                    except Exception:
                        pass
    finally:
        coordinator.signal()
