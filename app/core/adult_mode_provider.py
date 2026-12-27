"""The provider contract the mode's engine is written against.

The mode never calls a cloud provider on its own. A backend declares whether it
runs on this machine, whether it needs a download, and under which licence; a
cloud backend runs only when the caller passes recorded consent. The fake
backend exists so the engine's request, result, error and cancellation paths can
be tested without downloading or starting any model.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence

from core import adult_mode_storage as storage

MAX_REQUEST_CHARS = 16_000


class ProviderError(RuntimeError):
    """The request cannot be made as asked."""


class CloudConsentRequired(ProviderError):
    """A cloud backend was asked for without the user's recorded consent."""


@dataclass(frozen=True)
class ProviderDescriptor:
    """What a backend is, before anything is downloaded or started."""

    name: str
    local: bool
    requires_download: bool
    license: str = "unspecified"

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ProviderError("A provider needs a name")
        if not isinstance(self.local, bool) or not isinstance(self.requires_download, bool):
            raise ProviderError("A provider must say whether it is local and needs a download")


@dataclass(frozen=True)
class ProviderRequest:
    """One turn asked of the engine."""

    text: str
    profile_id: str
    session_id: str
    max_tokens: int = 512

    def __post_init__(self):
        if not isinstance(self.text, str) or not self.text.strip():
            raise ProviderError("An empty request is not sent to the engine")
        if len(self.text) > MAX_REQUEST_CHARS:
            raise ProviderError("That request is too long for the engine")
        if not isinstance(self.profile_id, str) or not self.profile_id.strip():
            raise ProviderError("A request needs the profile it belongs to")
        if not isinstance(self.session_id, str) or not self.session_id.strip():
            raise ProviderError("A request needs the session it belongs to")
        if not isinstance(self.max_tokens, int) or self.max_tokens <= 0:
            raise ProviderError("max_tokens must be a positive number")


@dataclass(frozen=True)
class ProviderResult:
    """One answer, or the reason there is none."""

    text: str = ""
    tokens: int = 0
    finish_reason: str = "stop"
    error: str = ""

    @property
    def ok(self) -> bool:
        return not self.error


@dataclass
class FakeBackend:
    """A scripted backend: no model, no network, no files."""

    descriptor: ProviderDescriptor = field(
        default_factory=lambda: ProviderDescriptor(
            name="fake", local=True, requires_download=False, license="test only"
        )
    )
    replies: Sequence[str] = ("This is a scripted reply.",)
    fail_with: str = ""

    def __post_init__(self):
        self.requests: list[ProviderRequest] = []
        self.cancelled = False
        self._index = 0

    def cancel(self) -> None:
        self.cancelled = True

    def complete(self, request: ProviderRequest) -> ProviderResult:
        if not isinstance(request, ProviderRequest):
            raise ProviderError("The engine only accepts a ProviderRequest")
        self.requests.append(request)
        if self.cancelled:
            return ProviderResult(finish_reason="cancelled", error="cancelled")
        if self.fail_with:
            return ProviderResult(finish_reason="error", error=self.fail_with)
        if not self.replies:
            return ProviderResult(finish_reason="error", error="the backend has nothing to say")
        text = self.replies[self._index % len(self.replies)]
        self._index += 1
        return ProviderResult(text=text, tokens=len(text.split()), finish_reason="stop")


def guard(descriptor: ProviderDescriptor, *, cloud_consent: bool = False) -> None:
    """Refuse a cloud backend unless the user's consent is recorded."""
    if not descriptor.local and not cloud_consent:
        raise CloudConsentRequired(
            "This backend runs in the cloud; it needs your recorded consent first"
        )


def request(backend, item: ProviderRequest, *, cloud_consent: bool = False) -> ProviderResult:
    """Ask a backend for one turn, with the mode's rules applied first."""
    storage.require_unlocked("use the engine")
    descriptor = getattr(backend, "descriptor", None)
    if not isinstance(descriptor, ProviderDescriptor):
        raise ProviderError("A backend must declare what it is before it is used")
    guard(descriptor, cloud_consent=cloud_consent)
    return backend.complete(item)


def descriptors(backends: Iterable) -> list[dict]:
    """What the model screen lists, before anything is downloaded or started."""
    rows = []
    for backend in backends:
        descriptor = getattr(backend, "descriptor", None)
        if not isinstance(descriptor, ProviderDescriptor):
            continue
        rows.append(
            {
                "name": descriptor.name,
                "local": descriptor.local,
                "requires_download": descriptor.requires_download,
                "license": descriptor.license,
            }
        )
    return rows
