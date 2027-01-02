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

import json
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


# ---------------------------------------------------------------------------------------------
# Cloud models: what leaves this machine, asked once per model, off until somebody says yes.
#
# Ahmed is careful about privacy - he keeps the banking apps away from the assistant - so a
# cloud model that sends something off this machine without asking is not a technical fault, it
# is a broken promise. The rules this half keeps:
#
#   1. Nothing leaves the machine until the person says yes, and a no is remembered.
#   2. The answer belongs to one model, not to "the cloud": yes to a local model is not yes to a
#      hosted one, and yes to one hosted model is not yes to another.
#   3. The screen names exactly what leaves - "the words you type", "the pictures you attach" -
#      never the word "data".
#   4. Refusing is the same size as agreeing: one call, no second asking.
#   5. The agreement is stored with the date it was given, and can be withdrawn.
#   6. With no connection or no key, it says so instead of promising something that cannot happen.
# ---------------------------------------------------------------------------------------------

CLOUD_FILE = "batman_cloud_model_consent.json"


@dataclass(frozen=True)
class CloudModel:
    """A model that answers from somewhere else, and exactly what it would be sent."""

    model_id: str
    provider: str
    leaves_device: tuple
    endpoint: str = ""

    def __post_init__(self):
        if not str(self.model_id or "").strip():
            raise ModelConsentError("a cloud model needs an id to be agreed to")
        if not str(self.provider or "").strip():
            raise ModelConsentError("a cloud model needs a provider named")
        leaves = tuple(str(item).strip() for item in (self.leaves_device or ()) if str(item).strip())
        if not leaves:
            raise ModelConsentError(
                "a cloud model has to say what leaves this machine, or there is nothing to agree to")
        object.__setattr__(self, "leaves_device", leaves)

    def describe(self) -> str:
        return f"{self.model_id} ({self.provider}) sends: " + ", ".join(self.leaves_device)


def _cloud_path():
    from core.paths import config_dir
    return config_dir() / CLOUD_FILE


def _read_cloud() -> dict:
    path = _cloud_path()
    if not path.exists():
        return {}
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return {}
    return rows if isinstance(rows, dict) else {}


def _write_cloud(rows: dict) -> None:
    import os
    import tempfile
    path = _cloud_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".cloud-consent-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(rows, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _cloud_key(model_id: str, profile_id: str) -> str:
    return f"{profile_id}/{model_id}"


def record_cloud_consent(model: CloudModel, *, profile_id: str, accepted: bool,
                         now: float | None = None) -> dict:
    """Store the person's answer for one model, with the date it was given."""
    if not isinstance(model, CloudModel):
        raise ModelConsentError("there is no cloud model to agree to")
    if not str(profile_id or "").strip():
        raise ModelConsentError("an answer belongs to a person, and none was named")
    when = time.time() if now is None else float(now)
    row = {"accepted": bool(accepted), "at": when,
           "leaves_device": list(model.leaves_device), "provider": model.provider}
    rows = _read_cloud()
    rows[_cloud_key(model.model_id, str(profile_id))] = row
    _write_cloud(rows)
    return dict(row)


def cloud_consent(model: CloudModel, *, profile_id: str) -> dict | None:
    """What this person said about this model, or None when they have not been asked."""
    if not isinstance(model, CloudModel):
        raise ModelConsentError("there is no cloud model to look up")
    return _read_cloud().get(_cloud_key(model.model_id, str(profile_id)))


def may_send(model: CloudModel, *, profile_id: str) -> bool:
    """Off until somebody says yes: no answer, a no, or another model's yes all mean no."""
    row = cloud_consent(model, profile_id=profile_id)
    return bool(row and row.get("accepted"))


def refusal_remembered(model: CloudModel, *, profile_id: str) -> bool:
    """True when this person has already said no, so the question is not asked again."""
    row = cloud_consent(model, profile_id=profile_id)
    return bool(row is not None and not row.get("accepted"))


def withdraw_cloud_consent(model: CloudModel, *, profile_id: str) -> bool:
    """Take the agreement back; the next send needs a new answer."""
    if not isinstance(model, CloudModel):
        raise ModelConsentError("there is no cloud model to withdraw")
    rows = _read_cloud()
    key = _cloud_key(model.model_id, str(profile_id))
    if key not in rows:
        return False
    del rows[key]
    _write_cloud(rows)
    return True


def can_ask(model: CloudModel, *, online: bool = True, has_key: bool = True) -> tuple:
    """Whether the question can be asked at all, and why not when it cannot.

    A screen must not offer a choice that cannot be honoured: with no connection or no key the
    honest answer is that nothing can be sent right now, not a promise.
    """
    if not isinstance(model, CloudModel):
        return False, "there is no cloud model to ask about"
    if not has_key:
        return False, f"{model.provider} has no key on this machine, so nothing can be sent"
    if not online:
        return False, "this machine is not connected, so nothing can be sent right now"
    return True, ""


class CloudConsentRequired(RuntimeError):
    """Raised when something would be sent off this machine without a yes for that model."""

    def __init__(self, model: CloudModel, profile_id: str):
        self.model = model
        self.profile_id = profile_id
        super().__init__(
            f"{model.describe()} - nothing has been sent, and this machine needs a yes first")


#: The hosted models this build knows how to talk to, each with what it would be given.
GEMINI = CloudModel(
    "gemini-live", "Google",
    ("the words you type", "the pictures you attach", "the files you ask about"),
)


def gemini_model() -> CloudModel:
    return GEMINI


def require_cloud(model: CloudModel, *, profile_id: str) -> None:
    """Let the send through, or stop it and say which model needs a yes.

    A caller that catches nothing is still safe: the send never happens, and the message names
    the model and what it would have taken.
    """
    if may_send(model, profile_id=profile_id):
        return
    raise CloudConsentRequired(model, profile_id)


def configured(profile_id: str) -> list:
    """The cloud models this build can use, with what this person has said about each."""
    rows = []
    for model in (GEMINI,):
        row = cloud_consent(model, profile_id=profile_id)
        rows.append({
            "model": model.model_id,
            "provider": model.provider,
            "sends": list(model.leaves_device),
            "state": "allowed" if row and row.get("accepted")
            else ("refused" if row is not None else "not asked"),
            "at": (row or {}).get("at"),
        })
    return rows


def has_key() -> bool:
    """Whether this machine holds a key for the hosted model.

    Read here rather than from the client module, so the screen can say "there is no key"
    without building a client and without importing the network stack.
    """
    from core.paths import config_dir
    path = config_dir() / "api_keys.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return False
    return bool(str(data.get("gemini_api_key") or "").strip())
