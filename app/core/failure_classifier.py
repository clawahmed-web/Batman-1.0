"""Conservative reconnect failure classification.

Only failures that are demonstrably transient are eligible for automatic retry.
Unknown failures are surfaced as actionable faults instead of being retried forever.
"""
from __future__ import annotations

import errno
import re
import socket


_TRANSIENT_HTTP_CODES = {408, 425, 429, 500, 502, 503, 504}
_PERMANENT_HTTP_CODES = {400, 401, 403, 404, 405, 409, 422}
_TRANSIENT_ERRNOS = {
    errno.ECONNABORTED,
    errno.ECONNREFUSED,
    errno.ECONNRESET,
    errno.EHOSTUNREACH,
    errno.ENETDOWN,
    errno.ENETUNREACH,
    errno.ETIMEDOUT,
    errno.EPIPE,
}
_TRANSIENT_TEXT = (
    "timed out",
    "timeout",
    "temporarily unavailable",
    "resource_exhausted",
    "deadline_exceeded",
    "connection reset",
    "connection refused",
    "temporary failure in name resolution",
    "name or service not known",
    "network is unreachable",
    "server disconnected",
    "remote end closed connection",
)


def _leaves(error: BaseException):
    if isinstance(error, BaseExceptionGroup):
        for child in error.exceptions:
            yield from _leaves(child)
    else:
        yield error


def _status_code(error: BaseException) -> int | None:
    for attr in ("status_code", "status", "code"):
        value = getattr(error, attr, None)
        if isinstance(value, int):
            return value
        # SDK response status wrappers often expose an integer via .value.
        nested = getattr(value, "value", None)
        if isinstance(nested, int):
            return nested
    return None


def _classify_leaf(error: BaseException) -> str:
    if isinstance(error, (TimeoutError, ConnectionError, socket.timeout)):
        return "transient"

    if isinstance(error, OSError):
        if error.errno in _TRANSIENT_ERRNOS:
            return "transient"
        # DNS temporary failure is retryable; permanent lookup failure is not.
        if isinstance(error, socket.gaierror) and error.errno == getattr(socket, "EAI_AGAIN", None):
            return "transient"
        return "action_required"

    status = _status_code(error)
    if status in _TRANSIENT_HTTP_CODES:
        return "transient"
    if status in _PERMANENT_HTTP_CODES:
        return "action_required"

    message = str(error).lower()
    if re.search(r"(?<!\d)(?:408|425|429|500|502|503|504)(?!\d)", message):
        return "transient"
    if any(token in message for token in _TRANSIENT_TEXT):
        return "transient"
    if any(token in message for token in (
        "invalid_argument", "api key not valid", "permission denied",
        "unauthorized", "forbidden", "not found", "unsupported",
        "unknown name", "unexpected keyword",
    )):
        return "action_required"
    return "action_required"


def classify_failure(error: BaseException) -> str:
    """Return 'transient' only when every leaf is a known transient failure."""
    leaves = list(_leaves(error))
    if not leaves:
        return "action_required"
    if all(_classify_leaf(item) == "transient" for item in leaves):
        return "transient"
    return "action_required"
