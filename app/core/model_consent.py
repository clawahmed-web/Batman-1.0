"""Nothing is downloaded or started until the person has seen what it is and agreed.

The matrix forbids downloading or running a model automatically without showing its name, its
size, where it comes from, its licence, and getting the person's agreement. All five, in front of
them, before anything happens - not in a log afterwards, not in a settings page they never open.

So an offer is a thing a person reads: it refuses to exist unless it can say all five, and it
prints the size in the unit a person thinks in. The agreement is the person's, expires, and is
spent on one thing. A download that was not offered is refused, and so is a file whose size is
not the size that was shown - "it turned out bigger" is exactly how a person ends up with
something they did not agree to.

Starting a model is a second question with its own answer: agreeing to the download is not
agreeing to run it, and a model that is not on the machine cannot be started.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

PERSON = "person"
ASSISTANT = "assistant"

TOKEN_SECONDS = 600


class ModelConsentError(RuntimeError):
    """The model cannot be offered, downloaded or started as asked."""


@dataclass(frozen=True)
class Offer:
    """What a person is shown before anything is fetched."""

    name: str
    size_bytes: int
    source: str
    license: str
    purpose: str

    def __post_init__(self):
        for name in ("name", "source", "license", "purpose"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ModelConsentError(f"an offer says its {name.replace('_', ' ')}")
        if not isinstance(self.size_bytes, int) or isinstance(self.size_bytes, bool) \
                or self.size_bytes <= 0:
            raise ModelConsentError("an offer says how big the file is")

    def size_text(self) -> str:
        size = float(self.size_bytes)
        for unit in ("بايت", "كيلوبايت", "ميجابايت", "جيجابايت"):
            if size < 1024 or unit == "جيجابايت":
                return f"{size:.1f} {unit}" if unit != "بايت" else f"{int(size)} بايت"
            size /= 1024
        return f"{size:.1f} جيجابايت"

    def describe(self) -> str:
        return (f"{self.name} — {self.size_text()} — من {self.source} — "
                f"الترخيص {self.license} — علشان {self.purpose}")


@dataclass
class Agreement:
    """The person's answer about one offer, spent on one thing."""

    offer: Offer
    at: float
    what: str
    spent: bool = False

    def live(self, *, now: float) -> bool:
        return not self.spent and (now - self.at) <= TOKEN_SECONDS


@dataclass
class Gate:
    """The offers made, the answers given, and what was fetched and started."""

    now: float | None = None
    downloads: dict = field(default_factory=dict)
    running: dict = field(default_factory=dict)
    log: list = field(default_factory=list)

    # -- offering ----------------------------------------------------------
    def offer(self, *, name, size_bytes, source, license, purpose) -> Offer:
        entry = Offer(name=name, size_bytes=size_bytes, source=source, license=license,
                      purpose=purpose)
        self._record("offered", entry.name, entry.describe())
        return entry

    def agree(self, offer: Offer, *, by: str, what: str = "download") -> Agreement:
        if not isinstance(offer, Offer):
            raise ModelConsentError("there is no offer to agree to")
        if by != PERSON:
            raise ModelConsentError("the model cannot agree to its own download")
        if what not in ("download", "run"):
            raise ModelConsentError("an agreement is for a download or for a run")
        agreement = Agreement(offer=offer, at=self._now(), what=what)
        self._record("agreed", offer.name, f"{what} agreed")
        return agreement

    # -- doing -------------------------------------------------------------
    def download(self, offer: Offer, agreement: Agreement) -> dict:
        self._use(offer, agreement, "download")
        self.downloads[offer.name] = {"size_bytes": offer.size_bytes, "source": offer.source,
                                      "license": offer.license, "at": self._now()}
        self._record("downloaded", offer.name, offer.size_text())
        return dict(self.downloads[offer.name])

    def check_size(self, offer: Offer, actual_bytes: int) -> None:
        """A file that is not the size that was shown is not the file that was agreed to."""
        if not isinstance(actual_bytes, int) or actual_bytes <= 0:
            raise ModelConsentError("the file has no size to check")
        if actual_bytes != offer.size_bytes:
            raise ModelConsentError(
                f"the file is {actual_bytes} bytes and the person agreed to {offer.size_bytes}")

    def run(self, offer: Offer, agreement: Agreement) -> dict:
        if isinstance(offer, Offer) and offer.name not in self.downloads:
            raise ModelConsentError("that model is not on the machine, so it cannot be started")
        self._use(offer, agreement, "run")
        self.running[offer.name] = {"at": self._now(), "license": offer.license}
        self._record("running", offer.name, "started with the person's agreement")
        return dict(self.running[offer.name])

    def _use(self, offer, agreement, what) -> None:
        if not isinstance(offer, Offer):
            raise ModelConsentError("there is no offer")
        if not isinstance(agreement, Agreement):
            raise ModelConsentError(f"a {what} needs the person's agreement first")
        if agreement.what != what:
            raise ModelConsentError(f"that agreement was for a {agreement.what}, not a {what}")
        if agreement.offer.name != offer.name:
            raise ModelConsentError("that agreement was for another model")
        if agreement.spent:
            raise ModelConsentError("that agreement was already used")
        if not agreement.live(now=self._now()):
            raise ModelConsentError("that agreement has expired; ask again")
        agreement.spent = True

    def _now(self) -> float:
        return time.monotonic() if self.now is None else float(self.now)

    def _record(self, event: str, name: str, detail: str) -> None:
        self.log.append({"at": self._now(), "event": event, "model": name, "detail": detail})
