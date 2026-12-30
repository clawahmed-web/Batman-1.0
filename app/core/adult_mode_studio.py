"""The studio side of the mode: a body with named parts, outfits, poses and scenes.

The mode's characters already exist with a fixed adult identity. What was missing is
what a scene is made of: the body described part by part with values, the clothes and
how far they are on, the pose, and the scene the character is standing in.

This module builds that structure and nothing else. The words that describe a body, an
outfit, a pose or a scene are **slots**: they start empty, they belong to the person
using the mode, and nothing here writes them. A studio full of empty slots is a correct
studio; a studio that filled them in for him would be putting words in his mouth.

The rules:

* every part of the body has a name from a fixed list, and every value on it is either a
  number from 0 to 100 or a short string - so a value cannot become free text that
  quietly turns into content;
* a character's studio lives under the mode's own root and is only readable while the
  mode is unlocked, so Normal Mode never sees it;
* saving and loading is per character, and a save never removes another character's file;
* an outfit's layers come off in the order they were put on, and putting one back is a
  separate act;
* a pose adjusts named values on named parts; an adjustment to a part that does not
  exist is refused rather than ignored;
* a scene names its participants and their poses and outfits, and refuses to point at a
  character that is not in it;
* what is sent to a model is the character's fixed identity plus the slots the person
  filled. If nothing is filled, there is nothing to send and the module says so.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

from core import adult_mode, adult_mode_provider as provider, adult_mode_storage as storage

STUDIO_DIR_NAME = "studio"
MAX_TEXT = 2_000
MAX_SHORT = 200

#: The parts a body is described by. Fixed, so a value cannot invent a new part.
PART_NAMES = (
    "head", "face", "hair", "neck", "shoulders", "chest", "back", "waist",
    "hips", "arms", "hands", "thighs", "legs", "feet",
)
#: The values every part may carry. The words themselves are the person's to write.
ATTRIBUTES = ("shape", "size", "tone", "detail")
#: The slots a studio starts with. All empty; the person fills them.
SLOT_TEMPLATE = (
    "body.notes", "outfit.notes", "pose.notes", "scene.notes", "voice.notes", "scene.prompt",
)

WORN = "worn"
REMOVED = "removed"


class StudioError(RuntimeError):
    """The studio cannot do what was asked."""


class StudioLocked(StudioError):
    """The mode is not unlocked, so its studio is not readable."""


# --- the gate ---------------------------------------------------------------

def gate_status() -> dict:
    """Whether the studio may be opened, and why not when it may not."""
    state = adult_mode.status()
    return {
        "open": state["state"] == adult_mode.STATE_UNLOCKED,
        "state": state["state"],
        "activated": state["activated"],
        "age_attested": state["age_attested"],
    }


def require_open() -> None:
    """Refuse everything while the mode is off or locked. Off is the default."""
    status = gate_status()
    if not status["open"]:
        raise StudioLocked(
            "the mode is " + status["state"] + "; the studio opens only while it is unlocked")


# --- the body ---------------------------------------------------------------

def _check_part(part: str) -> str:
    if part not in PART_NAMES:
        raise StudioError(f"{part!r} is not a part of the body this studio describes")
    return part


def _check_value(value):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise StudioError("a value is a number from 0 to 100 or a short string")
    if isinstance(value, int):
        if not 0 <= value <= 100:
            raise StudioError("a number on the body runs from 0 to 100")
        return value
    if not value.strip():
        raise StudioError("a value that is a string cannot be empty")
    if len(value) > MAX_SHORT:
        raise StudioError("a value that is a string is short; long text belongs in a slot")
    return value


@dataclass
class Body:
    """The parts, each with the values the person set on it."""

    values: dict = field(default_factory=dict)

    def __post_init__(self):
        cleaned = {}
        for part, attributes in dict(self.values or {}).items():
            _check_part(part)
            if not isinstance(attributes, Mapping):
                raise StudioError(f"the values for {part!r} are a mapping of attribute to value")
            inner = {}
            for attribute, value in attributes.items():
                if attribute not in ATTRIBUTES:
                    raise StudioError(f"{attribute!r} is not an attribute this studio records")
                inner[attribute] = _check_value(value)
            cleaned[part] = inner
        self.values = cleaned

    def set(self, part: str, attribute: str, value) -> "Body":
        _check_part(part)
        if attribute not in ATTRIBUTES:
            raise StudioError(f"{attribute!r} is not an attribute this studio records")
        self.values.setdefault(part, {})[attribute] = _check_value(value)
        return self

    def get(self, part: str, attribute: str, default=None):
        return self.values.get(part, {}).get(attribute, default)

    def described_parts(self) -> list:
        return sorted(part for part, attributes in self.values.items() if attributes)


# --- outfits ----------------------------------------------------------------

@dataclass
class Layer:
    """One piece of clothing, and whether it is still on."""

    id: str
    name: str
    covers: Sequence[str] = ()
    state: str = WORN

    def __post_init__(self):
        if not str(self.id or "").strip():
            raise StudioError("a layer needs an id")
        if not str(self.name or "").strip():
            raise StudioError("a layer needs a name a person can read")
        if self.state not in (WORN, REMOVED):
            raise StudioError("a layer is either worn or removed")
        object.__setattr__(self, "covers", tuple(_check_part(part) for part in self.covers))


@dataclass
class Outfit:
    """Layers in the order they go on. Taking one off does not touch the others."""

    id: str
    name: str
    layers: list = field(default_factory=list)

    def __post_init__(self):
        if not str(self.id or "").strip():
            raise StudioError("an outfit needs an id")
        if not str(self.name or "").strip():
            raise StudioError("an outfit needs a name")
        seen = set()
        for layer in self.layers:
            if layer.id in seen:
                raise StudioError(f"two layers share the id {layer.id!r}")
            seen.add(layer.id)

    def layer(self, layer_id: str) -> Layer:
        for layer in self.layers:
            if layer.id == layer_id:
                return layer
        raise StudioError(f"this outfit has no layer called {layer_id!r}")

    def undress(self, layer_id: str) -> "Outfit":
        """Take one layer off. The layers under it stay exactly as they were."""
        self.layer(layer_id).state = REMOVED
        return self

    def dress(self, layer_id: str) -> "Outfit":
        self.layer(layer_id).state = WORN
        return self

    def worn(self) -> list:
        return [layer.id for layer in self.layers if layer.state == WORN]

    def removed(self) -> list:
        return [layer.id for layer in self.layers if layer.state == REMOVED]

    def uncovered(self) -> list:
        """Parts no worn layer covers."""
        covered = {part for layer in self.layers if layer.state == WORN for part in layer.covers}
        return [part for part in PART_NAMES if part not in covered]


# --- poses and scenes -------------------------------------------------------

@dataclass
class Pose:
    """Adjustments to named values on named parts."""

    id: str
    name: str
    adjustments: dict = field(default_factory=dict)

    def __post_init__(self):
        if not str(self.id or "").strip():
            raise StudioError("a pose needs an id")
        if not str(self.name or "").strip():
            raise StudioError("a pose needs a name")
        cleaned = {}
        for part, attributes in dict(self.adjustments or {}).items():
            _check_part(part)
            if not isinstance(attributes, Mapping):
                raise StudioError(f"the adjustments for {part!r} are attribute to value")
            cleaned[part] = {}
            for attribute, value in attributes.items():
                if attribute not in ATTRIBUTES:
                    raise StudioError(f"{attribute!r} is not an attribute this studio records")
                cleaned[part][attribute] = _check_value(value)
        self.adjustments = cleaned

    def apply(self, body: Body) -> Body:
        for part, attributes in self.adjustments.items():
            for attribute, value in attributes.items():
                body.set(part, attribute, value)
        return body


@dataclass
class Scene:
    """Who is in it, what they are wearing and doing, and where."""

    id: str
    name: str
    location: str
    participants: Sequence[str] = ()
    poses: Mapping = field(default_factory=dict)
    outfits: Mapping = field(default_factory=dict)

    def __post_init__(self):
        if not str(self.id or "").strip():
            raise StudioError("a scene needs an id")
        if not str(self.name or "").strip():
            raise StudioError("a scene needs a name")
        if not str(self.location or "").strip():
            raise StudioError("a scene happens somewhere")
        people = tuple(self.participants or ())
        if not people:
            raise StudioError("a scene needs at least one character in it")
        object.__setattr__(self, "participants", people)
        for mapping, label in ((self.poses, "pose"), (self.outfits, "outfit")):
            for character_id in dict(mapping or {}):
                if character_id not in people:
                    raise StudioError(
                        f"the {label} is set for {character_id!r}, who is not in this scene")
        object.__setattr__(self, "poses", dict(self.poses or {}))
        object.__setattr__(self, "outfits", dict(self.outfits or {}))


# --- the whole studio for one character -------------------------------------

@dataclass
class Studio:
    """Everything the studio holds for one character, plus the slots to fill."""

    profile_id: str
    character_id: str
    body: Body = field(default_factory=Body)
    outfits: list = field(default_factory=list)
    poses: list = field(default_factory=list)
    scenes: list = field(default_factory=list)
    slots: dict = field(default_factory=dict)
    updated_at: str = ""

    def __post_init__(self):
        for value, label in ((self.profile_id, "profile"), (self.character_id, "character")):
            if not str(value or "").strip():
                raise StudioError(f"a studio belongs to one {label}")
        if not isinstance(self.body, Body):
            raise StudioError("a studio has a body")
        self.slots = {str(key): str(value) for key, value in dict(self.slots or {}).items()}

    # slots ---------------------------------------------------------------

    def slot_names(self) -> list:
        """Every slot: the template's, plus one per outfit, pose and scene."""
        names = list(SLOT_TEMPLATE)
        for outfit in self.outfits:
            names.append(f"outfit.{outfit.id}.notes")
        for pose in self.poses:
            names.append(f"pose.{pose.id}.notes")
        for scene in self.scenes:
            names.append(f"scene.{scene.id}.notes")
        return names

    def slot(self, name: str) -> str:
        return self.slots.get(name, "")

    def set_slot(self, name: str, text: str) -> "Studio":
        """Write a slot. This is the person's words, so nothing here fills it for them."""
        if not str(name or "").strip():
            raise StudioError("a slot needs a name")
        if not isinstance(text, str):
            raise StudioError("a slot holds text")
        if len(text) > MAX_TEXT:
            raise StudioError("that slot is longer than the studio keeps")
        self.slots[name] = text
        return self

    def filled_slots(self) -> dict:
        return {name: text for name, text in self.slots.items() if text.strip()}

    def empty_slots(self) -> list:
        return [name for name in self.slot_names() if not self.slot(name).strip()]

    def progress(self) -> dict:
        names = self.slot_names()
        filled = [name for name in names if self.slot(name).strip()]
        return {"filled": len(filled), "total": len(names),
                "empty": len(names) - len(filled),
                "ready": bool(filled)}

    # lookups -------------------------------------------------------------

    def outfit(self, outfit_id: str) -> Outfit:
        for outfit in self.outfits:
            if outfit.id == outfit_id:
                return outfit
        raise StudioError(f"this studio has no outfit called {outfit_id!r}")

    def pose(self, pose_id: str) -> Pose:
        for pose in self.poses:
            if pose.id == pose_id:
                return pose
        raise StudioError(f"this studio has no pose called {pose_id!r}")

    def scene(self, scene_id: str) -> Scene:
        for scene in self.scenes:
            if scene.id == scene_id:
                return scene
        raise StudioError(f"this studio has no scene called {scene_id!r}")

    def describe(self) -> dict:
        """What the studio screen shows, without any of the person's text."""
        return {
            "character": self.character_id,
            "parts": self.body.described_parts(),
            "outfits": [{"id": outfit.id, "worn": outfit.worn(), "removed": outfit.removed()}
                        for outfit in self.outfits],
            "poses": [pose.id for pose in self.poses],
            "scenes": [scene.id for scene in self.scenes],
            "slots": self.progress(),
        }


# --- storage ----------------------------------------------------------------

def studio_root() -> Path:
    return storage.root() / STUDIO_DIR_NAME


def store_path(profile_id: str, character_id: str) -> Path:
    for value in (profile_id, character_id):
        if not str(value or "").strip() or "/" in str(value) or "\\" in str(value):
            raise StudioError("a studio path is built from a plain profile and character id")
    return storage.require_inside_root(studio_root() / str(profile_id) / f"{character_id}.json")


def _as_dict(studio: Studio) -> dict:
    return {
        "profile_id": studio.profile_id,
        "character_id": studio.character_id,
        "body": {"values": studio.body.values},
        "outfits": [{"id": o.id, "name": o.name,
                     "layers": [{"id": l.id, "name": l.name, "covers": list(l.covers),
                                 "state": l.state} for l in o.layers]} for o in studio.outfits],
        "poses": [{"id": p.id, "name": p.name, "adjustments": p.adjustments} for p in studio.poses],
        "scenes": [{"id": s.id, "name": s.name, "location": s.location,
                    "participants": list(s.participants), "poses": s.poses,
                    "outfits": s.outfits} for s in studio.scenes],
        "slots": studio.slots,
        "updated_at": studio.updated_at,
    }


def _from_dict(payload: dict) -> Studio:
    studio = Studio(
        profile_id=payload["profile_id"],
        character_id=payload["character_id"],
        body=Body(values=payload.get("body", {}).get("values", {})),
        outfits=[Outfit(id=o["id"], name=o["name"],
                        layers=[Layer(**layer) for layer in o.get("layers", [])])
                 for o in payload.get("outfits", [])],
        poses=[Pose(id=p["id"], name=p["name"], adjustments=p.get("adjustments", {}))
               for p in payload.get("poses", [])],
        scenes=[Scene(**scene) for scene in payload.get("scenes", [])],
        slots=payload.get("slots", {}),
        updated_at=payload.get("updated_at", ""),
    )
    return studio


def save(studio: Studio) -> Path:
    """Write one character's studio. Another character's file is not touched."""
    require_open()
    path = store_path(studio.profile_id, studio.character_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    studio.updated_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(_as_dict(studio), ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    os.replace(temporary, path)
    return path


def load(profile_id: str, character_id: str) -> Studio:
    require_open()
    path = store_path(profile_id, character_id)
    if not path.is_file():
        raise StudioError(f"{character_id!r} has no studio yet")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise StudioError(f"the studio cannot be read: {exc}") from exc
    return _from_dict(payload)


def characters_with_studio(profile_id: str) -> list:
    """The characters that already have a studio saved, without opening any of them."""
    require_open()
    folder = storage.require_inside_root(studio_root() / str(profile_id))
    if not folder.is_dir():
        return []
    return sorted(path.stem for path in folder.glob("*.json"))


# --- wiring to the model ----------------------------------------------------

@dataclass
class StudioBackend:
    """A model the person plugged in, and whether it may answer an explicit turn."""

    descriptor: provider.ProviderDescriptor
    backend: object
    explicit: bool = False

    def __post_init__(self):
        if not isinstance(self.descriptor, provider.ProviderDescriptor):
            raise StudioError("a studio backend declares what it is")
        if not isinstance(self.explicit, bool):
            raise StudioError("a studio backend says plainly whether it may answer this mode")


def route(backends, *, explicit: bool = True):
    """Pick the backend the person wired for this mode. Never a silent second choice."""
    candidates = [item for item in backends if item.explicit is bool(explicit)]
    if not candidates:
        raise StudioError(
            "no backend is wired for " + ("this mode" if explicit else "normal turns"))
    if len(candidates) > 1:
        raise StudioError("more than one backend is wired for this mode; pick one")
    return candidates[0]


def compose(studio: Studio) -> str:
    """The character's fixed identity plus the slots the person filled, and nothing else."""
    filled = studio.filled_slots()
    if not filled:
        raise StudioError("every slot is empty, so there is nothing to send yet")
    lines = [f"character: {studio.character_id}"]
    for name in sorted(filled):
        lines.append(f"{name}: {filled[name]}")
    return "\n".join(lines)


def request_for(studio: Studio, *, session_id: str, max_tokens: int = 512) -> provider.ProviderRequest:
    """Build the turn that goes to the model, with the mode's own text in it."""
    require_open()
    return provider.ProviderRequest(
        text=compose(studio),
        profile_id=studio.profile_id,
        session_id=session_id,
        max_tokens=max_tokens,
    )


def send(studio: Studio, backends, *, session_id: str, cloud_consent: bool = False,
         max_tokens: int = 512) -> provider.ProviderResult:
    """Route, build and send one turn. A cloud backend still needs recorded consent."""
    chosen = route(backends, explicit=True)
    # The descriptor the person wired is the one that decides, not whatever the object
    # underneath happens to call itself.
    provider.guard(chosen.descriptor, cloud_consent=cloud_consent)
    request = request_for(studio, session_id=session_id, max_tokens=max_tokens)
    return provider.request(chosen.backend, request, cloud_consent=cloud_consent)
