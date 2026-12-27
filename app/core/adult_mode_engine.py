"""The mode's engine process, started only after its file is verified.

The engine runs as its own process, bound to loopback, started from an argument
list with no shell in between, and stopped for real when the mode locks or the
application closes. Nothing here downloads a model or picks one: a spec names the
file and its checksum, and a mismatch stops the start.
"""
from __future__ import annotations

import hashlib
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")
_CHUNK = 1024 * 1024


class EngineError(RuntimeError):
    """The engine cannot be started as asked."""


@dataclass(frozen=True)
class EngineSpec:
    """Everything needed to start the engine, checked before any process exists."""

    command: Sequence[str]
    model_path: Path
    model_sha256: str
    host: str = "127.0.0.1"
    port: int = 8080

    def __post_init__(self):
        command = tuple(self.command or ())
        if not command or any(not isinstance(part, str) or not part for part in command):
            raise EngineError("The engine needs an argument list")
        object.__setattr__(self, "command", command)
        if self.host not in LOOPBACK_HOSTS:
            raise EngineError("The engine may only listen on this machine")
        if not isinstance(self.port, int) or not 1024 <= self.port <= 65535:
            raise EngineError("That port is not usable for the engine")
        if not isinstance(self.model_sha256, str) or len(self.model_sha256) != 64:
            raise EngineError("A model file needs its SHA-256 before it runs")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(_CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(spec: EngineSpec) -> Path:
    """Return the model file only when it is there and matches its checksum."""
    path = Path(spec.model_path).expanduser()
    if not path.is_file() or path.is_symlink():
        raise EngineError("The model file is missing")
    if file_sha256(path) != spec.model_sha256.lower():
        raise EngineError("The model file does not match its checksum")
    return path


@dataclass
class Supervisor:
    """Start, stop and cancel one engine process."""

    spec: EngineSpec
    popen: object = subprocess.Popen
    _process: object = field(default=None, init=False, repr=False)
    cancelled: bool = field(default=False, init=False)

    def endpoint(self) -> str:
        host = "127.0.0.1" if self.spec.host == "localhost" else self.spec.host
        return f"http://{host}:{self.spec.port}/"

    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def start(self):
        if self.is_running():
            raise EngineError("The engine is already running")
        model = verify(self.spec)
        self.cancelled = False
        self._process = self.popen(
            list(self.spec.command),
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            cwd=str(model.parent),
        )
        return self._process

    def stop(self, timeout: float = 5.0) -> None:
        process = self._process
        if process is None:
            return
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=timeout)
        self._process = None

    def cancel(self) -> None:
        self.cancelled = True
        self.stop()
