"""Human-controlled, assistant-scoped consent for cross-profile data sharing.

Persistent grants are narrowly keyed by (recipient profile, scope). No grant is
created by a model/tool parameter. A human must press ALWAYS ALLOW on the
permission banner. All other requests are one-operation approvals, and the
adult-fantasy scope is deliberately never eligible for a persistent grant.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

PERSISTENT_SCOPES = frozenset({"memory", "tasks", "files", "conversation_context"})
ONE_TIME_ONLY_SCOPES = frozenset({"adult_fantasy"})
ALL_SCOPES = PERSISTENT_SCOPES | ONE_TIME_ONLY_SCOPES
REQUEST_TIMEOUT_SECONDS = 90.0
MAX_PENDING_REQUESTS = 32


@dataclass
class _Pending:
    request_id: str
    sender: str
    recipient: str
    scope: str
    title: str
    detail: str
    run: Callable[[], str]
    report: Optional[Callable[[str], None]]
    on_cancel: Optional[Callable[[], None]]
    created_at: float
    allow_always: bool
    ready: bool = False


_lock = threading.RLock()
_pending: dict[str, _Pending] = {}
_active_request_id = ""
_displayed_request_id = ""
_transitioning = False
_show_cb = None
_hide_cb = None
_log_cb = None


def _config_dir() -> Path:
    from core.paths import config_dir
    return config_dir()


def _known_profile(profile_id: str) -> bool:
    from core.assistant_profiles import initialize_profiles
    return isinstance(profile_id, str) and profile_id in initialize_profiles()


def _validate(sender: str, recipient: str, scope: str) -> None:
    if not _known_profile(sender) or not _known_profile(recipient):
        raise ValueError("Unknown assistant profile")
    if not isinstance(scope, str) or scope not in ALL_SCOPES:
        raise ValueError("Unknown permission scope")


def _store_path() -> Path:
    return _config_dir() / "batman_permissions.json"


def _audit_path() -> Path:
    return _config_dir() / "batman_permission_audit.jsonl"


def _read_store() -> dict:
    path = _store_path()
    if not path.exists():
        return {"version": 1, "grants": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("Permission store is unreadable; persistent grants are disabled") from exc
    if (not isinstance(data, dict) or type(data.get("version")) is not int
            or data.get("version") != 1 or not isinstance(data.get("grants"), list)):
        raise ValueError("Permission store has an unsupported or invalid format")
    valid = []
    for row in data["grants"]:
        if (isinstance(row, dict)
                and _known_profile(row.get("sender"))
                and _known_profile(row.get("recipient"))
                and isinstance(row.get("scope"), str)
                and row.get("scope") in PERSISTENT_SCOPES):
            valid.append({"sender": row["sender"], "recipient": row["recipient"],
                          "scope": row["scope"], "created": str(row.get("created", ""))})
    return {"version": 1, "grants": valid}


def _write_store(data: dict) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def _audit(event: str, sender: str, recipient: str, scope: str) -> None:
    path = _audit_path()
    row = {
        "at": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "sender": sender,
        "recipient": recipient,
        "scope": scope,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError as exc:
        _log(f"ERR: Permission audit could not be written: {exc}")


def bind(show, hide, log=None) -> None:
    """Bind the human consent surface. The model never receives its callbacks."""
    global _show_cb, _hide_cb, _log_cb
    _show_cb, _hide_cb, _log_cb = show, hide, log


def _log(message: str) -> None:
    if _log_cb:
        try:
            _log_cb(message)
        except Exception:
            pass


def _present_next() -> None:
    """Display the oldest live request; expired queued requests fail closed."""
    global _active_request_id, _displayed_request_id, _transitioning
    while True:
        expired = None
        failed = None
        hide_expired = False
        with _lock:
            if _transitioning:
                return
            if _active_request_id and _active_request_id in _pending:
                request_id = _active_request_id
                pending = _pending[request_id]
                if (_displayed_request_id == request_id
                        and time.monotonic() - pending.created_at <= REQUEST_TIMEOUT_SECONDS):
                    return
            else:
                _active_request_id = ""
                _displayed_request_id = ""
                request_id = ""
                pending = None
                for candidate_id, candidate in tuple(_pending.items()):
                    if time.monotonic() - candidate.created_at > REQUEST_TIMEOUT_SECONDS:
                        _pending.pop(candidate_id, None)
                        expired = candidate
                        break
                    if not candidate.ready:
                        return
                    request_id, pending = candidate_id, candidate
                    _active_request_id = candidate_id
                    break
                if pending is None and expired is None:
                    return
            if pending is not None:
                if time.monotonic() - pending.created_at > REQUEST_TIMEOUT_SECONDS:
                    _pending.pop(request_id, None)
                    hide_expired = _displayed_request_id == request_id
                    if hide_expired:
                        _transitioning = True
                    _active_request_id = ""
                    _displayed_request_id = ""
                    expired = pending
                else:
                    try:
                        if _show_cb is None:
                            raise RuntimeError("Permission UI is unavailable")
                        # The callback emits a Qt signal; holding this lock keeps
                        # a concurrent revoke from displaying a stale request.
                        _show_cb(request_id, pending.title, pending.detail, pending.allow_always)
                        _displayed_request_id = request_id
                        return
                    except Exception:
                        _pending.pop(request_id, None)
                        _active_request_id = ""
                        _displayed_request_id = ""
                        failed = pending
        if expired is not None:
            if hide_expired and _hide_cb:
                try:
                    _hide_cb()
                except Exception:
                    pass
            if expired.on_cancel:
                try:
                    expired.on_cancel()
                except Exception:
                    pass
            _audit("expired", expired.sender, expired.recipient, expired.scope)
            if hide_expired:
                with _lock:
                    _transitioning = False
            continue
        if failed is not None:
            if failed.on_cancel:
                try:
                    failed.on_cancel()
                except Exception:
                    pass
            _audit("denied_ui_error", failed.sender, failed.recipient, failed.scope)
            _log("ERR: Permission request could not be displayed; request denied.")
            continue


def has_grant(sender_profile_id: str, recipient_profile_id: str, scope: str) -> bool:
    if (not isinstance(scope, str) or scope not in PERSISTENT_SCOPES
            or not _known_profile(sender_profile_id)
            or not _known_profile(recipient_profile_id)):
        return False
    with _lock:
        try:
            store = _read_store()
        except ValueError as exc:
            _log(f"ERR: {exc}")
            return False
        return any(row["sender"] == sender_profile_id
                   and row["recipient"] == recipient_profile_id and row["scope"] == scope
                   for row in store["grants"])


def list_grants() -> list[dict]:
    with _lock:
        try:
            return list(_read_store()["grants"])
        except ValueError as exc:
            _log(f"ERR: {exc}")
            return []


def revoke_grant(sender_profile_id: str, recipient_profile_id: str,
                 scope: str | None = None) -> int:
    if not _known_profile(sender_profile_id) or not _known_profile(recipient_profile_id):
        raise ValueError("Unknown assistant profile")
    if scope is not None and (not isinstance(scope, str) or scope not in PERSISTENT_SCOPES):
        raise ValueError("Unknown or non-persistent permission scope")
    with _lock:
        store = _read_store()
        before = len(store["grants"])
        store["grants"] = [
            row for row in store["grants"]
            if not (row["sender"] == sender_profile_id
                    and row["recipient"] == recipient_profile_id
                    and (scope is None or row["scope"] == scope))
        ]
        removed = before - len(store["grants"])
        if removed:
            _write_store(store)
            _audit("revoked", sender_profile_id, recipient_profile_id, scope or "all")
            _log(f"SYS: Revoked {removed} persistent permission grant(s) from {sender_profile_id} to {recipient_profile_id}.")
        return removed


def _grant_always(sender: str, recipient: str, scope: str) -> None:
    if scope not in PERSISTENT_SCOPES:
        raise ValueError("This scope only supports per-operation approval")
    with _lock:
        store = _read_store()
        if not any(row["sender"] == sender and row["recipient"] == recipient
                   and row["scope"] == scope for row in store["grants"]):
            store["grants"].append({
                "sender": sender,
                "recipient": recipient,
                "scope": scope,
                "created": datetime.now(timezone.utc).isoformat(),
            })
            _write_store(store)


def _run_approved(p: _Pending) -> None:
    def worker():
        try:
            result = p.run() or "Done."
            _audit("share_executed", p.sender, p.recipient, p.scope)
        except Exception as exc:
            result = f"It failed: {exc}"
            _audit("execution_failed", p.sender, p.recipient, p.scope)
            _log(f"ERR: Approved share failed — {exc}")
        if p.report:
            try:
                p.report(str(result))
            except Exception as exc:
                _log(f"ERR: Permission result callback failed — {exc}")
    threading.Thread(target=worker, daemon=True,
                     name=f"permission-{p.request_id[:8]}").start()


def request_share(sender_profile_id: str, recipient_profile_id: str, scope: str,
                  title: str, detail: str, run: Callable[[], str],
                  report: Optional[Callable[[str], None]] = None,
                  on_cancel: Optional[Callable[[], None]] = None,
                  on_request: Optional[Callable[[str], None]] = None) -> str:
    """Request one cross-assistant share. A grant can skip the prompt only for
    its exact recipient and scope. Otherwise requests are queued FIFO and each
    must receive its own visible once/always/deny decision. Payloads stay in memory.
    """
    _validate(sender_profile_id, recipient_profile_id, scope)
    if not str(title or "").strip() or not str(detail or "").strip():
        raise ValueError("A share request must describe the recipient and exact data being shared")
    if not callable(run):
        raise ValueError("A share operation must provide a callable")
    if sender_profile_id == recipient_profile_id:
        p = _Pending("self", sender_profile_id, recipient_profile_id, scope,
                     title, detail, run, report, on_cancel, time.monotonic(), False)
        _run_approved(p)
        return "allowed_same_assistant"
    if has_grant(sender_profile_id, recipient_profile_id, scope):
        p = _Pending("grant", sender_profile_id, recipient_profile_id, scope,
                     title, detail, run, report, on_cancel, time.monotonic(), False)
        _audit("allowed_by_grant", sender_profile_id, recipient_profile_id, scope)
        _run_approved(p)
        return "allowed_by_grant"
    if _show_cb is None:
        if on_cancel:
            on_cancel()
        _audit("denied_no_ui", sender_profile_id, recipient_profile_id, scope)
        return "denied_no_ui"
    with _lock:
        if len(_pending) >= MAX_PENDING_REQUESTS:
            if on_cancel:
                on_cancel()
            _audit("denied_queue_full", sender_profile_id, recipient_profile_id, scope)
            return "denied_queue_full"
        request_id = uuid.uuid4().hex
        from core.assistant_profiles import initialize_profiles
        profiles = initialize_profiles()
        sender_name = profiles[sender_profile_id].display_name
        recipient_name = profiles[recipient_profile_id].display_name
        visible_title = f"{sender_name} → {recipient_name}: {str(title).strip()}"
        visible_detail = f"Scope: {scope.replace('_', ' ')}. {str(detail).strip()}"
        p = _Pending(request_id, sender_profile_id, recipient_profile_id, scope,
                     visible_title[:120], visible_detail[:500], run, report, on_cancel,
                     time.monotonic(), scope in PERSISTENT_SCOPES)
        _pending[request_id] = p
    if on_request:
        try:
            on_request(request_id)
        except Exception as exc:
            with _lock:
                _pending.pop(request_id, None)
                if _active_request_id == request_id:
                    _active_request_id = ""
                    _displayed_request_id = ""
            if on_cancel:
                on_cancel()
            _audit("denied_request_tracking_error", sender_profile_id, recipient_profile_id, scope)
            _present_next()
            return f"denied_request_tracking_error: {exc}"
    with _lock:
        if request_id in _pending:
            _pending[request_id].ready = True
    _audit("requested", sender_profile_id, recipient_profile_id, scope)
    _present_next()
    return "approval_pending"


def resolve_request(request_id: str, choice: str, *, queued_only: bool = False) -> bool:
    """Resolve the exact live request; only the visible request can be approved.

    Queued requests may be cancelled by their owning runtime, but cannot be
    approved until their own consent banner is visible.
    """
    global _active_request_id, _displayed_request_id, _transitioning
    if not isinstance(choice, str):
        choice = "deny"
    with _lock:
        p = _pending.get(request_id)
        if p is None:
            return False
        is_active = request_id == _active_request_id
        if queued_only and is_active:
            return False
        if not is_active and choice != "deny":
            return False
        _pending.pop(request_id, None)
        if is_active:
            _active_request_id = ""
            _displayed_request_id = ""
            _transitioning = True
    if is_active:
        try:
            if _hide_cb:
                _hide_cb()
        except Exception:
            pass
        finally:
            with _lock:
                _transitioning = False
        _present_next()
    if time.monotonic() - p.created_at > REQUEST_TIMEOUT_SECONDS:
        choice = "deny"
        _audit("expired", p.sender, p.recipient, p.scope)
    if choice == "always":
        if not p.allow_always or p.scope not in PERSISTENT_SCOPES:
            choice = "deny"
        else:
            try:
                _grant_always(p.sender, p.recipient, p.scope)
                _audit("grant_always", p.sender, p.recipient, p.scope)
            except (OSError, ValueError) as exc:
                _log(f"ERR: Could not save persistent grant; this share is once-only: {exc}")
                choice = "once"
    if choice in {"once", "always"}:
        _audit("approved_always" if choice == "always" else "approved_once",
               p.sender, p.recipient, p.scope)
        _log(f"SYS: Share approved ({'always' if choice == 'always' else 'once'}) — {p.title}")
        _run_approved(p)
        return True
    if p.on_cancel:
        try:
            p.on_cancel()
        except Exception:
            pass
    _audit("denied", p.sender, p.recipient, p.scope)
    _log(f"SYS: Share denied — {p.title}")
    return True


def request_state(request_id: str) -> str:
    """Return ephemeral consent state for one request: active, queued, or none."""
    if not isinstance(request_id, str) or not request_id:
        return "none"
    with _lock:
        if request_id not in _pending:
            return "none"
        if (_active_request_id == request_id
                and _displayed_request_id == request_id
                and not _transitioning):
            return "active"
        return "queued"


def pending_request_id() -> str:
    """Return only the request currently shown to the user."""
    with _lock:
        return _active_request_id if _active_request_id in _pending else ""
