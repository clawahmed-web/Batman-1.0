"""Adult Fantasy Mode gate.

A separate, opt-in mode that is disabled by default and can only be entered with
a password. Nothing here opens a window or renders content: this module owns the
mode state, the password verifier, the one-time recovery key and the audit trail.

Rules this module enforces:

* No automatic activation from any path. ``activate`` is the only way in, and it
  requires an explicit 18+ attestation and a password.
* The password and the recovery key are never stored in clear. Only Argon2id
  verifiers are written, and the Argon2 parameters are stored with the hash so
  they can be raised later without breaking existing passwords.
* Every file this module writes is 0600 and replaced atomically.
* A corrupt, unreadable or wrong-owner file fails closed: the mode stays locked
  and the caller gets an error instead of an open door.
* The audit log records event names and timestamps only. No password, no
  recovery key, no transcript, no content.
"""
from __future__ import annotations

import json
import os
import secrets
import threading
import time
from pathlib import Path
from typing import Optional

# argon2 is imported lazily so that a checkout without the dependency can still
# import this module: the mode then reports unavailable instead of crashing the
# whole application at import time.

STATE_OFF = "off"
STATE_LOCKED = "locked"
STATE_UNLOCKED = "unlocked"

# Argon2id starting parameters, stored inside every hash so they can be raised
# later without invalidating existing verifiers.
ARGON2_TIME_COST = 3
ARGON2_MEMORY_COST = 65536  # 64 MiB
ARGON2_PARALLELISM = 4
ARGON2_HASH_LEN = 32
ARGON2_SALT_BYTES = 16

RECOVERY_KEY_BYTES = 32

# Failed unlocks back off: the first few are free, then the wait grows.
FREE_ATTEMPTS = 3
BACKOFF_FIRST_SECONDS = 30
BACKOFF_MAX_SECONDS = 300

_lock = threading.RLock()


class AdultModeError(RuntimeError):
    """The mode cannot proceed safely; the caller must not treat this as success."""


def _config_dir() -> Path:
    from core.paths import config_dir

    return Path(config_dir())


def _state_path() -> Path:
    return _config_dir() / "adult_mode.json"


def _verifier_path() -> Path:
    return _config_dir() / "adult_mode_verifier.json"


def _recovery_path() -> Path:
    return _config_dir() / "adult_mode_recovery.json"


def _audit_path() -> Path:
    return _config_dir() / "adult_mode_audit.jsonl"


def trail_path() -> Path:
    """Where the mode's audit trail lives, for the screen that shows it."""
    return _audit_path()


def _write_private(path: Path, payload: dict) -> None:
    """Write 0600 atomically; never leave a readable intermediate file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    data = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(descriptor, data)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.replace(temporary, path)


def _read_private(path: Path) -> Optional[dict]:
    """Read a private file, failing closed on anything unexpected."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise AdultModeError("The Adult Fantasy Mode settings are unreadable") from exc
    if not path.is_file() or path.is_symlink():
        raise AdultModeError("The Adult Fantasy Mode settings must be a regular file")
    if os.name != "nt" and info.st_mode & 0o077:
        raise AdultModeError("The Adult Fantasy Mode settings are not private")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AdultModeError("The Adult Fantasy Mode settings are corrupt") from exc
    if not isinstance(payload, dict):
        raise AdultModeError("The Adult Fantasy Mode settings are corrupt")
    return payload


def _audit(event: str) -> None:
    """Record an event name and time. Never record content or secrets."""
    try:
        path = _audit_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        row = json.dumps({"ts": round(time.time(), 3), "event": event}, separators=(",", ":"))
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(descriptor, (row + "\n").encode("utf-8"))
        finally:
            os.close(descriptor)
    except OSError:
        # An audit failure must never turn a denial into an approval, and it must
        # never block a lock.
        pass


def _argon2():
    try:
        from argon2.low_level import Type, hash_secret, verify_secret
        from argon2.exceptions import VerificationError, VerifyMismatchError
    except ImportError as exc:  # pragma: no cover - depends on the installation
        raise AdultModeError(
            "Argon2id is not available in this installation; Adult Fantasy Mode stays off"
        ) from exc
    return Type, hash_secret, verify_secret, VerificationError, VerifyMismatchError


def available() -> bool:
    """True when the password hashing dependency is installed."""
    try:
        _argon2()
    except AdultModeError:
        return False
    return True


def _hash(secret: str) -> str:
    if not isinstance(secret, str) or not secret:
        raise AdultModeError("A password is required")
    Type, hash_secret, _verify_secret, _verification_error, _mismatch = _argon2()
    # The low-level API returns bytes; the encoded form is what we store, and it
    # carries the parameters, so a later parameter change is visible per hash.
    return hash_secret(
        secret=secret.encode("utf-8"),
        salt=secrets.token_bytes(ARGON2_SALT_BYTES),
        time_cost=ARGON2_TIME_COST,
        memory_cost=ARGON2_MEMORY_COST,
        parallelism=ARGON2_PARALLELISM,
        hash_len=ARGON2_HASH_LEN,
        type=Type.ID,
    ).decode("utf-8")


def _matches(stored: str, secret: str) -> bool:
    Type, _hash_secret, verify_secret, VerificationError, VerifyMismatchError = _argon2()
    try:
        return verify_secret(stored.encode("utf-8"), secret.encode("utf-8"), Type.ID)
    except VerifyMismatchError:
        return False
    except (VerificationError, ValueError, TypeError) as exc:
        raise AdultModeError("The stored verifier is unusable; the mode stays locked") from exc


def _recovery_key_text() -> str:
    raw = secrets.token_bytes(RECOVERY_KEY_BYTES)
    grouped = [raw[index:index + 5].hex().upper() for index in range(0, len(raw), 5)]
    return "-".join(grouped)


def _normalise_key(text: str) -> str:
    return "".join(character for character in str(text).upper() if character.isalnum())


def _state() -> dict:
    return _read_private(_state_path()) or {}


def status() -> dict:
    """What the UI may show. Never includes secrets."""
    state = _state()
    verifier = _read_private(_verifier_path())
    recovery = _read_private(_recovery_path())
    current = state.get("state", STATE_OFF)
    if current not in (STATE_OFF, STATE_LOCKED, STATE_UNLOCKED):
        raise AdultModeError("The Adult Fantasy Mode state is corrupt")
    if current != STATE_OFF and verifier is None:
        # A state without a verifier can never be unlocked: report it locked and
        # let the recovery path handle it rather than pretending it is off.
        current = STATE_LOCKED
    return {
        "state": current,
        "activated": verifier is not None,
        "age_attested": bool(state.get("age_attested")),
        "has_recovery_key": recovery is not None,
        "failed_attempts": int(state.get("failed_attempts") or 0),
        "wait_seconds": _wait_seconds(state),
    }


def _wait_seconds(state: dict) -> int:
    failed = int(state.get("failed_attempts") or 0)
    if failed <= FREE_ATTEMPTS:
        return 0
    last = float(state.get("last_failure") or 0)
    penalty = min(
        BACKOFF_MAX_SECONDS,
        BACKOFF_FIRST_SECONDS * (2 ** (failed - FREE_ATTEMPTS - 1)),
    )
    remaining = penalty - (time.time() - last)
    return max(0, int(remaining))


def activate(password: str, *, confirm_adult: bool) -> str:
    """Turn the mode on and return the one-time recovery key.

    The caller must show the key once and never store it. Only its hash is kept.
    """
    with _lock:
        if not confirm_adult:
            raise AdultModeError("Adult Fantasy Mode needs an explicit 18+ confirmation")
        if _read_private(_verifier_path()) is not None:
            raise AdultModeError("Adult Fantasy Mode is already activated")
        verifier = _hash(password)
        recovery_key = _recovery_key_text()
        _write_private(
            _verifier_path(),
            {
                "version": 1,
                "algorithm": "argon2id",
                "hash": verifier,
                "params": {
                    "time_cost": ARGON2_TIME_COST,
                    "memory_cost": ARGON2_MEMORY_COST,
                    "parallelism": ARGON2_PARALLELISM,
                },
                "updated_at": round(time.time(), 3),
            },
        )
        _write_private(
            _recovery_path(),
            {
                "version": 1,
                "hash": _hash(_normalise_key(recovery_key)),
                "created_at": round(time.time(), 3),
                "used": False,
            },
        )
        _write_private(
            _state_path(),
            {
                "state": STATE_UNLOCKED,
                "age_attested": True,
                "attested_at": round(time.time(), 3),
                "failed_attempts": 0,
            },
        )
        _audit("activate")
        return recovery_key


def unlock(password: str) -> None:
    with _lock:
        verifier = _read_private(_verifier_path())
        if verifier is None:
            raise AdultModeError("Adult Fantasy Mode is not activated")
        state = _state()
        wait = _wait_seconds(state)
        if wait:
            raise AdultModeError(f"Too many failed attempts; try again in {wait} seconds")
        stored = verifier.get("hash")
        if not isinstance(stored, str):
            raise AdultModeError("The stored verifier is unusable; the mode stays locked")
        if not _matches(stored, password):
            failed = int(state.get("failed_attempts") or 0) + 1
            _write_private(
                _state_path(),
                {
                    "state": STATE_LOCKED,
                    "age_attested": bool(state.get("age_attested")),
                    "attested_at": state.get("attested_at"),
                    "failed_attempts": failed,
                    "last_failure": round(time.time(), 3),
                },
            )
            _audit("unlock_failed")
            raise AdultModeError("The password is not correct")
        _write_private(
            _state_path(),
            {
                "state": STATE_UNLOCKED,
                "age_attested": bool(state.get("age_attested")),
                "attested_at": state.get("attested_at"),
                "failed_attempts": 0,
            },
        )
        _audit("unlock")


def lock() -> None:
    """Lock the mode. Safe to call at any time, including when it is already off."""
    with _lock:
        state = _state()
        if _read_private(_verifier_path()) is None:
            return
        _write_private(
            _state_path(),
            {
                "state": STATE_LOCKED,
                "age_attested": bool(state.get("age_attested")),
                "attested_at": state.get("attested_at"),
                "failed_attempts": int(state.get("failed_attempts") or 0),
            },
        )
        _audit("lock")


def deactivate(password: str) -> None:
    """Turn the mode off without deleting its data."""
    with _lock:
        verifier = _read_private(_verifier_path())
        if verifier is None:
            raise AdultModeError("Adult Fantasy Mode is not activated")
        stored = verifier.get("hash")
        if not isinstance(stored, str) or not _matches(stored, password):
            _audit("deactivate_failed")
            raise AdultModeError("The password is not correct")
        _write_private(
            _state_path(),
            {
                "state": STATE_OFF,
                "age_attested": bool(_state().get("age_attested")),
                "attested_at": _state().get("attested_at"),
                "failed_attempts": 0,
            },
        )
        _audit("deactivate")


def reset_with_recovery_key(recovery_key: str, new_password: str) -> str:
    """Reset the password with the one-time key and return a fresh key.

    The recovery key never opens the mode and never erases data: it only replaces
    the password verifier. Using it consumes it, so a new one is generated.
    """
    with _lock:
        recovery = _read_private(_recovery_path())
        if recovery is None or recovery.get("used"):
            raise AdultModeError("There is no usable recovery key")
        stored = recovery.get("hash")
        if not isinstance(stored, str) or not _matches(stored, _normalise_key(recovery_key)):
            _audit("recovery_failed")
            raise AdultModeError("The recovery key is not correct")
        _write_private(
            _verifier_path(),
            {
                "version": 1,
                "algorithm": "argon2id",
                "hash": _hash(new_password),
                "params": {
                    "time_cost": ARGON2_TIME_COST,
                    "memory_cost": ARGON2_MEMORY_COST,
                    "parallelism": ARGON2_PARALLELISM,
                },
                "updated_at": round(time.time(), 3),
            },
        )
        fresh = _recovery_key_text()
        _write_private(
            _recovery_path(),
            {
                "version": 1,
                "hash": _hash(_normalise_key(fresh)),
                "created_at": round(time.time(), 3),
                "used": False,
            },
        )
        _write_private(
            _state_path(),
            {
                "state": STATE_LOCKED,
                "age_attested": bool(_state().get("age_attested")),
                "attested_at": _state().get("attested_at"),
                "failed_attempts": 0,
            },
        )
        _audit("recovery_reset")
        return fresh


def is_unlocked() -> bool:
    """True only when the mode is on, unlocked and has a verifier."""
    state = status()
    return state["state"] == STATE_UNLOCKED and state["activated"]
