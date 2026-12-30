"""Who may call the app's API, what they may do, and what a crash report may say.

The matrix asks for API authentication, version handling and error reports. The two
things that go wrong quietly here are a token that lives for ever in a log, and an error
report that carries the secret that caused the error.

The rules:

* a token is shown once, when it is made, and only its hash is kept - so a stolen file of
  tokens is not a set of keys;
* a token says what it may do, and a call outside that is refused by name, not by a bare
  "no";
* a token expires; an expired one is refused with that reason rather than as unknown;
* revoking takes effect immediately, and revoking something that is not there is refused
  rather than silently fine;
* a client older than the oldest version the app still speaks to is refused with the
  version it needs;
* an error report carries the error, where it happened and what was being done - and
  anything that looks like a secret is replaced before the report is written.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time

API_VERSION = 1
MIN_CLIENT_VERSION = 1

_TOKEN = re.compile(r"\b(sk-[A-Za-z0-9]{8,}|ghp_[A-Za-z0-9]{8,}|Bearer\s+\S+)")
_SECRET_FIELD = re.compile(r"(?i)(password|passwd|token|secret|api[_-]?key|authorization)")
REDACTED = "[redacted]"


class ApiError(RuntimeError):
    """The call cannot be made as asked."""


def _hash(token: str, salt: str) -> str:
    return hashlib.sha256((salt + token).encode("utf-8")).hexdigest()


class Api:
    """The tokens that exist, what each may do, and when each stops working."""

    def __init__(self, *, api_version: int = API_VERSION,
                 min_client_version: int = MIN_CLIENT_VERSION):
        self.api_version = api_version
        self.min_client_version = min_client_version
        self.tokens: dict = {}

    # --- tokens -----------------------------------------------------------

    def issue(self, name: str, scopes, *, ttl_seconds: int = 3600) -> dict:
        """Make a token. The token itself comes back once and is not stored."""
        if not str(name or "").strip():
            raise ApiError("a token belongs to a named client")
        if name in self.tokens:
            raise ApiError(f"there is already a token for {name!r}; revoke it first")
        scopes = sorted({str(scope) for scope in (scopes or [])})
        if not scopes:
            raise ApiError("a token with no scopes can do nothing, which is not a token")
        if not isinstance(ttl_seconds, int) or isinstance(ttl_seconds, bool) or ttl_seconds <= 0:
            raise ApiError("a token lives for a positive number of seconds")
        token = secrets.token_urlsafe(32)
        salt = secrets.token_hex(8)
        self.tokens[name] = {
            "salt": salt,
            "hash": _hash(token, salt),
            "scopes": scopes,
            "expires_at": time.time() + ttl_seconds,
        }
        return {"name": name, "token": token, "scopes": scopes}

    def revoke(self, name: str) -> None:
        if name not in self.tokens:
            raise ApiError(f"there is no token for {name!r}")
        del self.tokens[name]

    def _entry(self, token: str) -> dict:
        for name, entry in self.tokens.items():
            if hmac.compare_digest(_hash(token, entry["salt"]), entry["hash"]):
                return dict(entry, name=name)
        raise ApiError("that token is not one of ours")

    def verify(self, token: str, scope: str) -> dict:
        """Accept a call, or refuse it saying which of the reasons it was."""
        entry = self._entry(token)
        if time.time() >= entry["expires_at"]:
            raise ApiError(f"the token for {entry['name']!r} has expired")
        if scope not in entry["scopes"]:
            raise ApiError(f"{entry['name']!r} may not {scope}")
        return {"name": entry["name"], "scopes": entry["scopes"]}

    def list_tokens(self) -> list:
        """What exists, without anything that could be used as a key."""
        return [{"name": name, "scopes": entry["scopes"],
                 "expires_at": entry["expires_at"]} for name, entry in sorted(self.tokens.items())]

    # --- versions ---------------------------------------------------------

    def check_client(self, version: int) -> dict:
        """A client too old for this API is told which version it needs."""
        if not isinstance(version, int) or isinstance(version, bool) or version < 0:
            raise ApiError("a client version is a whole number")
        if version < self.min_client_version:
            raise ApiError(f"this client speaks version {version}; the app needs at least "
                           f"{self.min_client_version}")
        return {"api_version": self.api_version, "client_version": version}


def redact(value):
    """Take the secrets out of a value, whatever shape it is in."""
    if isinstance(value, dict):
        return {key: (REDACTED if _SECRET_FIELD.search(str(key)) else redact(item))
                for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    if isinstance(value, str):
        return _TOKEN.sub(REDACTED, value)
    return value


def error_report(error: BaseException, *, where: str = "", doing: str = "",
                 extra=None) -> dict:
    """What a crash report says, with anything secret already taken out."""
    if not isinstance(error, BaseException):
        raise ApiError("an error report is written from an exception")
    report = {
        "type": type(error).__name__,
        "message": str(error),
        "where": str(where or ""),
        "doing": str(doing or ""),
        "api_version": API_VERSION,
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if extra:
        report["extra"] = redact(extra)
    return redact(report)
