"""Cancellation classification for the reconnect supervisor."""
from __future__ import annotations


def contains_cancellation(error: BaseException) -> bool:
    """Return True when an exception or nested exception group contains cancellation.

    TaskGroup can wrap failures in BaseExceptionGroup. A cancellation nested
    anywhere in that tree must not be converted into a retryable connection
    failure: doing so can resurrect work while the event loop is shutting down.
    """
    import asyncio

    if isinstance(error, asyncio.CancelledError):
        return True
    if isinstance(error, BaseExceptionGroup):
        return any(contains_cancellation(child) for child in error.exceptions)
    return False
