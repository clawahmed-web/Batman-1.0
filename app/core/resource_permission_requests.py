"""Human-mediated request queue for OS-resource capabilities.

This broker is separate from core.permissions: it never routes assistant data.
It binds one visible resource request at a time to an exact request ID and
delegates the final grant to ResourceCapabilityManager. No UI means no access.
"""
from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass
from typing import Callable, Optional

from core.resource_capabilities import ResourceCapabilityManager, _OPERATIONS, _PERSISTENT, _resource_identity

REQUEST_TIMEOUT_SECONDS = 90.0
MAX_PENDING_REQUESTS = 32


@dataclass
class _Pending:
    request_id: str
    profile_id: str
    resource_type: str
    operation: str
    resource_id: str
    title: str
    detail: str
    run: Callable[[], str]
    report: Optional[Callable[[str], None]]
    on_cancel: Optional[Callable[[], None]]
    created_at: float
    allow_always: bool


class ResourcePermissionBroker:
    """FIFO UI gate whose approval is bound to one exact pending request."""

    def __init__(self, manager: ResourceCapabilityManager, *, clock=time.monotonic,
                 timer_factory=threading.Timer):
        self._manager = manager
        self._clock = clock
        self._timer_factory = timer_factory
        self._lock = threading.RLock()
        self._pending: dict[str, _Pending] = {}
        self._timers: dict[str, object] = {}
        self._active_id = ""
        self._displayed_id = ""
        self._transitioning = False
        self._show_cb = None
        self._hide_cb = None
        self._log_cb = None

    def bind(self, show, hide, log=None) -> None:
        with self._lock:
            self._show_cb, self._hide_cb, self._log_cb = show, hide, log

    def unbind(self) -> None:
        with self._lock:
            pending = list(self._pending.values())
            timers = list(self._timers.values())
            self._timers.clear()
            active = bool(self._active_id)
            self._pending.clear()
            self._active_id = self._displayed_id = ""
            self._transitioning = False
            hide = self._hide_cb
            self._show_cb = self._hide_cb = None
        for timer in timers:
            try:
                timer.cancel()
            except Exception:
                pass
        if active and hide:
            try:
                hide()
            except Exception:
                pass
        for item in pending:
            self._cancel(item)

    def _log(self, message: str) -> None:
        if self._log_cb:
            try:
                self._log_cb(message)
            except Exception:
                pass

    @staticmethod
    def _cancel(item: _Pending) -> None:
        if item.on_cancel:
            try:
                item.on_cancel()
            except Exception:
                pass

    @staticmethod
    def _run(item: _Pending) -> None:
        def worker():
            try:
                result = item.run() or "Done."
            except Exception as exc:
                result = f"Resource operation failed: {type(exc).__name__}."
            if item.report:
                try:
                    item.report(str(result))
                except Exception:
                    pass
        threading.Thread(target=worker, daemon=True,
                         name=f"resource-access-{item.request_id[:8]}").start()

    def request(self, profile_id: str, resource_type: str, operation: str,
                resource_id: str, title: str, detail: str,
                run: Callable[[], str], report=None, on_cancel=None) -> str:
        profile = self._manager._profile(profile_id)
        if resource_type not in _OPERATIONS or operation not in _OPERATIONS[resource_type]:
            raise ValueError("Unsupported resource operation")
        identity = _resource_identity(resource_type, resource_id)
        if len(identity) > 2048:
            raise ValueError("Resource identifier is too long to review safely")
        if not str(title or "").strip() or not str(detail or "").strip():
            raise ValueError("A resource request must describe the exact action and target")
        if not callable(run):
            raise ValueError("A resource request must provide a callable")

        # Existing exact-resource grants are checked at the last responsible
        # moment. A one-time grant is consumed here and cannot be replayed.
        if self._manager.authorize(profile, resource_type, operation, identity):
            item = _Pending("grant", profile, resource_type, operation, identity,
                            title, detail, run, report, on_cancel, self._clock(),
                            (resource_type, operation) in _PERSISTENT)
            self._run(item)
            return "allowed_by_grant"

        with self._lock:
            if self._show_cb is None:
                item = _Pending("", profile, resource_type, operation, identity,
                                title, detail, run, report, on_cancel, self._clock(),
                                (resource_type, operation) in _PERSISTENT)
                self._cancel(item)
                return "denied_no_ui"
            if len(self._pending) >= MAX_PENDING_REQUESTS:
                item = _Pending("", profile, resource_type, operation, identity,
                                title, detail, run, report, on_cancel, self._clock(),
                                (resource_type, operation) in _PERSISTENT)
                self._cancel(item)
                return "denied_queue_full"
            request_id = uuid.uuid4().hex
            item = _Pending(
                request_id, profile, resource_type, operation, identity,
                str(title).strip()[:120],
                f"{resource_type.replace('_', ' ')} · {operation}. {str(detail).strip()}"[:500],
                run, report, on_cancel, self._clock(),
                (resource_type, operation) in _PERSISTENT,
            )
            self._pending[request_id] = item
            timer = self._timer_factory(
                REQUEST_TIMEOUT_SECONDS, self.cancel, args=(request_id,)
            )
            timer.daemon = True
            self._timers[request_id] = timer
            timer.start()
        self._present_next()
        return ("approval_pending" if self.request_state(request_id) != "none"
                else "denied_ui_failure")

    def _present_next(self) -> None:
        while True:
            expired = None
            failed = None
            cleanup_timer = None
            with self._lock:
                if self._transitioning:
                    return
                if self._active_id and self._active_id in self._pending:
                    item = self._pending[self._active_id]
                    if self._displayed_id == self._active_id and self._clock() - item.created_at <= REQUEST_TIMEOUT_SECONDS:
                        return
                else:
                    self._active_id = self._displayed_id = ""
                    item = None
                    for request_id, candidate in tuple(self._pending.items()):
                        if self._clock() - candidate.created_at > REQUEST_TIMEOUT_SECONDS:
                            self._pending.pop(request_id, None)
                            cleanup_timer = self._timers.pop(request_id, None)
                            expired = candidate
                            break
                        self._active_id = request_id
                        item = candidate
                        break
                    if item is None and expired is None:
                        return
                if item is not None:
                    if self._clock() - item.created_at > REQUEST_TIMEOUT_SECONDS:
                        self._pending.pop(item.request_id, None)
                        cleanup_timer = self._timers.pop(item.request_id, None)
                        self._active_id = self._displayed_id = ""
                        expired = item
                    else:
                        try:
                            if self._show_cb is None:
                                raise RuntimeError("Resource permission UI is unavailable")
                            self._show_cb(item.request_id, item.profile_id,
                                          item.resource_type, item.operation,
                                          item.resource_id, item.title, item.detail,
                                          item.allow_always)
                            self._displayed_id = item.request_id
                            return
                        except Exception:
                            self._pending.pop(item.request_id, None)
                            cleanup_timer = self._timers.pop(item.request_id, None)
                            self._active_id = self._displayed_id = ""
                            failed = item
            if cleanup_timer is not None:
                try:
                    cleanup_timer.cancel()
                except Exception:
                    pass
            if expired is not None:
                self._cancel(expired)
                self._log("Resource permission request expired; operation denied.")
                continue
            if failed is not None:
                self._cancel(failed)
                self._log("Resource permission UI failed; operation denied.")
                continue

    def resolve(self, request_id: str, choice: str, *, queued_only: bool = False) -> bool:
        with self._lock:
            item = self._pending.get(request_id)
            if item is None:
                return False
            active = request_id == self._active_id and request_id == self._displayed_id
            if queued_only and active:
                return False
            if not active and choice != "deny":
                return False
            self._pending.pop(request_id, None)
            timer = self._timers.pop(request_id, None)
            if active:
                self._active_id = self._displayed_id = ""
                self._transitioning = True
                hide = self._hide_cb
            else:
                hide = None
        if timer is not None:
            try:
                timer.cancel()
            except Exception:
                pass
        if active and hide:
            try:
                hide()
            except Exception:
                pass
        if active:
            with self._lock:
                self._transitioning = False
            self._present_next()

        if self._clock() - item.created_at > REQUEST_TIMEOUT_SECONDS:
            choice = "deny"
        approved = False
        try:
            if choice == "once":
                self._manager.approve_once(item.profile_id, item.resource_type,
                                           item.operation, item.resource_id)
                approved = self._manager.authorize(item.profile_id, item.resource_type,
                                                   item.operation, item.resource_id)
            elif choice == "always" and item.allow_always:
                self._manager.approve_always(item.profile_id, item.resource_type,
                                             item.operation, item.resource_id)
                approved = self._manager.authorize(item.profile_id, item.resource_type,
                                                   item.operation, item.resource_id)
        except Exception as exc:
            # Any persistence or validation failure must release the caller as
            # denied; a UI callback must never leave an operation waiting.
            self._log(f"Resource permission could not be recorded; request denied ({type(exc).__name__}).")
        if approved:
            self._run(item)
            return True
        self._cancel(item)
        return True

    def cancel(self, request_id: str) -> bool:
        with self._lock:
            item = self._pending.pop(request_id, None)
            if item is None:
                return False
            timer = self._timers.pop(request_id, None)
            active = request_id == self._active_id
            if active:
                self._active_id = self._displayed_id = ""
                self._transitioning = True
                hide = self._hide_cb
            else:
                hide = None
        if timer is not None:
            try:
                timer.cancel()
            except Exception:
                pass
        if active and hide:
            try:
                hide()
            except Exception:
                pass
        if active:
            with self._lock:
                self._transitioning = False
        self._cancel(item)
        self._present_next()
        return True

    def pending_request_id(self) -> str:
        with self._lock:
            return self._active_id if self._displayed_id == self._active_id else ""

    def request_state(self, request_id: str) -> str:
        with self._lock:
            if request_id not in self._pending:
                return "none"
            if request_id == self._active_id and request_id == self._displayed_id:
                return "active"
            return "queued"

    def list_grants(self, profile_id: str | None = None) -> list[dict]:
        """Return persistent OS-resource grants only; pending one-time approvals are excluded."""
        return self._manager.list_grants(profile_id)

    def revoke_grant(self, profile_id: str, resource_type: str,
                     operation: str, resource_id: str) -> bool:
        """Revoke one exact persistent or pending resource capability."""
        return self._manager.revoke(profile_id, resource_type, operation, resource_id)


_default_broker: ResourcePermissionBroker | None = None
_default_lock = threading.Lock()


def default_broker() -> ResourcePermissionBroker:
    global _default_broker
    with _default_lock:
        if _default_broker is None:
            from core.paths import config_dir
            manager = ResourceCapabilityManager(config_dir() / "resource_capabilities.json")
            _default_broker = ResourcePermissionBroker(manager)
        return _default_broker


def bind(show, hide, log=None) -> None:
    default_broker().bind(show, hide, log)


def unbind() -> None:
    if _default_broker is not None:
        _default_broker.unbind()


def request(profile_id: str, resource_type: str, operation: str, resource_id: str,
            title: str, detail: str, run: Callable[[], str], report=None, on_cancel=None) -> str:
    return default_broker().request(profile_id, resource_type, operation, resource_id,
                                    title, detail, run, report, on_cancel)


def resolve(request_id: str, choice: str) -> bool:
    return default_broker().resolve(request_id, choice)


def cancel(request_id: str) -> bool:
    return default_broker().cancel(request_id)


def pending_request_id() -> str:
    return default_broker().pending_request_id()

def list_grants(profile_id: str | None = None) -> list[dict]:
    return default_broker().list_grants(profile_id)


def revoke_grant(profile_id: str, resource_type: str,
                 operation: str, resource_id: str) -> bool:
    return default_broker().revoke_grant(profile_id, resource_type, operation, resource_id)
