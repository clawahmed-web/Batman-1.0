"""Validated, per-assistant appearance settings for the future humanoid renderer.

This module stores configuration only. It does not claim to render a 3D avatar.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path


PROFILE_ID = re.compile(r"[a-z][a-z0-9_-]{0,31}")
HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}")

BODY_SHAPES = frozenset({"slim", "average", "athletic", "broad"})
FACE_SHAPES = frozenset({"oval", "square", "round", "heart"})
HAIR_STYLES = frozenset({"short", "medium", "long", "curly", "shaved", "none"})
OUTFITS = frozenset({"casual", "business", "tactical", "formal", "work", "light", "none", "custom"})
EXPRESSIONS = frozenset({"neutral", "happy", "thinking", "concerned", "focused"})
# Per-feature sliders of the bundled body; each is a morph target in the GLB.
FACE_DETAILS = frozenset({"eye", "nose", "mouth", "lips", "chin", "forehead", "cheeks", "ears", "head"})
BODY_DETAILS = frozenset({"chest", "waist", "hip", "buttocks", "shoulder", "arm", "thigh", "calf", "neck"})
# Files written before the per-feature sliders existed carry exactly these keys.
LEGACY_FIELDS = frozenset({
    "profile_id", "body_shape", "height_scale", "shoulder_scale", "waist_scale", "musculature",
    "face_shape", "hair_style", "hair_color", "eye_color", "skin_color", "outfit", "outfit_color",
    "expression", "pose",
})
POSES = frozenset({"idle", "standing", "arms_crossed", "seated"})


@dataclass(frozen=True)
class AvatarAppearance:
    profile_id: str
    body_shape: str = "athletic"
    height_scale: float = 1.0
    shoulder_scale: float = 1.0
    waist_scale: float = 1.0
    musculature: float = 0.5
    face_shape: str = "oval"
    hair_style: str = "short"
    hair_color: str = "#242424"
    eye_color: str = "#4b6b88"
    skin_color: str = "#c58f70"
    outfit: str = "business"
    outfit_color: str = "#202a3a"
    expression: str = "neutral"
    pose: str = "idle"
    face_details: dict = field(default_factory=dict)
    body_details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _bounded_number(value, name: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    result = float(value)
    if not minimum <= result <= maximum:
        raise ValueError(f"{name} is outside its allowed range")
    return round(result, 3)


def _choice(value, allowed: frozenset[str], name: str) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(f"Invalid {name}")
    return value


def _color(value, name: str) -> str:
    if not isinstance(value, str) or not HEX_COLOR.fullmatch(value):
        raise ValueError(f"Invalid {name}")
    return value.lower()


def _details(value, allowed: frozenset[str], name: str) -> dict:
    """A sparse map of slider name -> 0..1 value; unknown keys fail closed."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be a mapping")
    unknown = set(value) - set(allowed)
    if unknown:
        raise ValueError(f"Unknown {name}: {sorted(unknown)}")
    return {key: _bounded_number(amount, f"{name} {key}", 0.0, 1.0) for key, amount in value.items()}


def validate_appearance(value: AvatarAppearance, allowed_profiles=None) -> AvatarAppearance:
    if not isinstance(value, AvatarAppearance):
        raise ValueError("Expected AvatarAppearance")
    profile_id = value.profile_id
    if not isinstance(profile_id, str) or not PROFILE_ID.fullmatch(profile_id):
        raise ValueError("Invalid assistant profile ID")
    if allowed_profiles is not None and profile_id not in set(allowed_profiles):
        raise ValueError("Unknown assistant profile")
    return AvatarAppearance(
        profile_id=profile_id,
        body_shape=_choice(value.body_shape, BODY_SHAPES, "body shape"),
        height_scale=_bounded_number(value.height_scale, "height scale", 0.85, 1.15),
        shoulder_scale=_bounded_number(value.shoulder_scale, "shoulder scale", 0.8, 1.2),
        waist_scale=_bounded_number(value.waist_scale, "waist scale", 0.8, 1.2),
        musculature=_bounded_number(value.musculature, "musculature", 0.0, 1.0),
        face_shape=_choice(value.face_shape, FACE_SHAPES, "face shape"),
        hair_style=_choice(value.hair_style, HAIR_STYLES, "hair style"),
        hair_color=_color(value.hair_color, "hair color"),
        eye_color=_color(value.eye_color, "eye color"),
        skin_color=_color(value.skin_color, "skin color"),
        outfit=_choice(value.outfit, OUTFITS, "outfit"),
        outfit_color=_color(value.outfit_color, "outfit color"),
        expression=_choice(value.expression, EXPRESSIONS, "expression"),
        pose=_choice(value.pose, POSES, "pose"),
        face_details=_details(value.face_details, FACE_DETAILS, "face detail"),
        body_details=_details(value.body_details, BODY_DETAILS, "body detail"),
    )


class AvatarProfileStore:
    """Atomic JSON store; each assistant has an independent appearance file."""

    def __init__(self, root, allowed_profiles=None, mode_owned=False):
        self.root = Path(root).expanduser().resolve()
        if not mode_owned:
            from core import adult_mode_appearance

            adult_mode_appearance.assert_separate(self.root / "avatars")
        if allowed_profiles is None:
            from core.assistant_profiles import initialize_profiles
            allowed_profiles = initialize_profiles().keys()
        self.allowed_profiles = frozenset(allowed_profiles)
        if not self.allowed_profiles or any(
            not isinstance(item, str) or not PROFILE_ID.fullmatch(item)
            for item in self.allowed_profiles
        ):
            raise ValueError("Invalid allowed profile registry")

    def path_for(self, profile_id: str) -> Path:
        if not isinstance(profile_id, str) or not PROFILE_ID.fullmatch(profile_id):
            raise ValueError("Invalid assistant profile ID")
        if profile_id not in self.allowed_profiles:
            raise ValueError("Unknown assistant profile")
        return self.root / "avatars" / f"{profile_id}.json"

    def load(self, profile_id: str) -> AvatarAppearance:
        path = self.path_for(profile_id)
        if not path.exists():
            return AvatarAppearance(profile_id=profile_id)
        raw = json.loads(path.read_text(encoding="utf-8"))
        fields = set(AvatarAppearance.__dataclass_fields__)
        if not isinstance(raw, dict):
            raise ValueError("Invalid avatar profile document")
        if set(raw) == LEGACY_FIELDS:
            # A file from before the per-feature sliders: keep every stored value and start the
            # new sliders at neutral rather than failing the profile.
            raw = dict(raw)
            raw.setdefault("face_details", {})
            raw.setdefault("body_details", {})
        if set(raw) != fields:
            raise ValueError("Invalid avatar profile document")
        appearance = validate_appearance(AvatarAppearance(**raw), self.allowed_profiles)
        if appearance.profile_id != profile_id:
            raise ValueError("Avatar profile ownership mismatch")
        return appearance

    def save(self, appearance: AvatarAppearance) -> AvatarAppearance:
        clean = validate_appearance(appearance, self.allowed_profiles)
        path = self.path_for(clean.profile_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".avatar-", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(clean.to_dict(), stream, ensure_ascii=False, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return clean

    def reset(self, profile_id: str) -> AvatarAppearance:
        path = self.path_for(profile_id)
        if path.exists():
            path.unlink()
        return AvatarAppearance(profile_id=profile_id)
