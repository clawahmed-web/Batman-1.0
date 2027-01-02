"""What must never reach a log file: prompts, conversations, memory, passwords, keys.

A log is the easiest place in an app to leak from. It is written on every failure, it is copied
into crash reports, it is shipped to analytics, and nobody reads it before it goes. The matrix
asks for one rule: no prompt, no conversation text, no password, no code, no memory content in
logs, crash reports or analytics.

So nothing is written raw. Everything goes through here first, and two things happen:

* a field whose name says it holds prompt text, a conversation, memory content, a password, a
  token or a key is **not written at all** - the record keeps its size, so a log still says a
  prompt was 412 characters, and never what it said;
* every other string is scanned for the shapes secrets take - a bearer header, a key in a URL,
  a password in a query string, a private key block, a provider token - and each one is
  replaced by what kind of thing it was, not by its value.

The cleaning is recursive, so a secret inside a nested dict or a list is found too, and it is
idempotent, so cleaning an already-clean record changes nothing. ``verify`` reads a log file
back and names every line that still carries something it should not, which is how a test can
prove the rule instead of trusting it.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: A field whose name contains one of these is never written, only counted.
HIDDEN_NAMES = (
    "prompt", "message", "messages", "conversation", "transcript", "dialogue", "chat",
    "memory", "memories", "recall", "password", "passwd", "passphrase", "secret", "token",
    "api_key", "apikey", "access_key", "private_key", "credential", "cookie", "session_key",
    "content", "body", "text", "reply", "answer", "story", "scene_text",
)

#: Field names that stay readable because a log without them says nothing.
KEPT_NAMES = ("event", "name", "kind", "level", "where", "path", "module", "function",
              "line", "error_type", "count", "duration_ms", "at", "id", "reason", "code",
              "field", "action", "status")

_HIDDEN_MARK = "<hidden:{name} {size} chars>"

#: The shapes a secret takes. Each entry is (what to call it, pattern).
PATTERNS = (
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
                               re.S)),
    ("bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}")),
    ("openai-key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}")),
    ("github-token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("aws-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack-token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("url-password", re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s:@]+:[^/\s@]+@")),
    ("assigned-secret", re.compile(
        r"(?i)\b(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|auth)\b"
        r"\s*[=:]\s*[^\s,;&\"'}\)]{3,}")),
    # A long bare hex string is more likely a key than an identifier. Commit shas (40) stay
    # readable; a 64-character digest is redacted, so log a short prefix if you need one.
    ("long-hex", re.compile(r"\b[0-9a-fA-F]{64,}\b")),
)

_SECRET_MARK = "<redacted:{kind}>"

LEVELS = ("debug", "info", "warning", "error", "critical")


class LogGuardError(RuntimeError):
    """What the guard could not do, with the key an interface shows when it has one."""

    def __init__(self, message: str, key: str | None = None, **values):
        self.key = key
        self.values = dict(values)
        super().__init__(message)


@dataclass
class Record:
    """One line of the log, after it has been made safe to write."""

    level: str
    event: str
    fields: dict
    at: str

    def __post_init__(self):
        if self.level not in LEVELS:
            raise LogGuardError(f"{self.level!r} is not a log level")
        if not isinstance(self.event, str) or not self.event.strip():
            raise LogGuardError("a log line says what happened")
        if not isinstance(self.fields, dict):
            raise LogGuardError("a log line carries a mapping of fields")

    def as_dict(self) -> dict:
        out = {"at": self.at, "level": self.level, "event": self.event}
        out.update(self.fields)
        return out

    def line(self) -> str:
        return json.dumps(self.as_dict(), ensure_ascii=False, sort_keys=True)


def _is_hidden(name: str) -> bool:
    low = str(name).lower()
    if low in KEPT_NAMES:
        return False
    return any(part in low for part in HIDDEN_NAMES)


def clean_text(text: str) -> str:
    """Take the secrets out of one string, and say what kind each one was."""
    if not isinstance(text, str):
        return text
    cleaned = text
    for kind, pattern in PATTERNS:
        if kind == "url-password":
            cleaned = pattern.sub(lambda match: match.group(1) + _SECRET_MARK.format(kind=kind),
                                  cleaned)
        elif kind == "assigned-secret":
            cleaned = pattern.sub(lambda match: _redact_assignment(match), cleaned)
        else:
            cleaned = pattern.sub(_SECRET_MARK.format(kind=kind), cleaned)
    return cleaned


def _redact_assignment(match) -> str:
    whole = match.group(0)
    name, _, _value = re.split(r"([=:])", whole, maxsplit=1)
    return f"{name}{_SECRET_MARK.format(kind='assigned-secret')}"


def clean(value: Any, *, name: str = "") -> Any:
    """Make one value safe to write: hidden by name, cleaned by shape, recursed."""
    if name and _is_hidden(name):
        size = len(value) if isinstance(value, (str, bytes, list, tuple, dict)) else 0
        return _HIDDEN_MARK.format(name=name.lower(), size=size)
    if isinstance(value, str):
        return clean_text(value)
    if isinstance(value, dict):
        return {str(key): clean(item, name=str(key)) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(item, name=name) for item in value]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return clean_text(str(value))


class Logger:
    """Writes JSON lines that have been through the cleaner, and nothing else."""

    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self.written: list = []

    def write(self, event: str, *, level: str = "info", **fields) -> Record:
        record = Record(level=level, event=str(event), fields=clean(fields), at=_now())
        self.written.append(record)
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(record.line() + "\n")
        return record

    def crash(self, error: BaseException, *, where: str = "", include_message: bool = False) -> Record:
        """A crash report: what broke and where, never the values it was carrying.

        The message itself is not written by default, because an exception message is free text
        and the thing that threw it usually had the person's words in its hands - "cannot answer:
        <the prompt>" is exactly the line this rule exists to stop. What is kept is the type, the
        place, the chain of causes and a short digest so two reports of the same failure can be
        matched. A caller that has checked the message itself can ask for it; even then it goes
        through the cleaner.
        """
        raw = str(error)
        report = {
            "error_type": type(error).__name__,
            "reason": clean_text(raw) if include_message else f"<hidden:message {len(raw)} chars>",
            "digest": hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12],
            "where": where or _frame_of(error),
            "chain": [type(item).__name__ for item in _chain(error)],
        }
        return self.write("crash", level="error", **report)

    def analytics(self, name: str, **fields) -> Record:
        """The same rule for analytics: an event name and counts, never content."""
        return self.write(str(name), level="info", **fields)


def _chain(error: BaseException) -> list:
    seen = []
    current = error
    while current is not None and len(seen) < 10:
        seen.append(current)
        current = current.__cause__ or current.__context__
    return seen


def _frame_of(error: BaseException) -> str:
    """Where it happened, as file and line - the traceback text is not written."""
    trace = error.__traceback__
    if trace is None:
        return ""
    while trace.tb_next is not None:
        trace = trace.tb_next
    return f"{Path(trace.tb_frame.f_code.co_filename).name}:{trace.tb_lineno}"


def verify(path) -> list:
    """Read a log file back and name every line that still carries something it should not."""
    log_path = Path(path)
    if not log_path.is_file():
        raise LogGuardError("there is no log at that path", key="log_check.refused_no_log")
    problems = []
    for number, line in enumerate(log_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            problems.append({"line": number, "why": "not a log line",
                             "why_key": "log_guard.not_a_log_line", "why_values": {}})
            continue
        for key, value in row.items():
            if _is_hidden(key) and isinstance(value, str) and not value.startswith("<hidden:"):
                problems.append({"line": number, "why": f"{key} was written in the clear",
                                 "why_key": "log_guard.in_the_clear",
                                 "why_values": {"field": key}})
            if isinstance(value, str) and clean_text(value) != value:
                problems.append({"line": number, "why": f"{key} carries a secret",
                                 "why_key": "log_guard.carries_secret",
                                 "why_values": {"field": key}})
    return problems


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
