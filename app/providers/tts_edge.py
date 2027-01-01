"""Microsoft Edge speech provider: no API key, multilingual voice catalogue.

The voice catalogue is fetched from the service when the provider settings are
opened. Voice IDs are stored as provider values; labels include locale and
gender so users can distinguish regional voices. Audio is converted to the
24 kHz mono PCM format expected by the BATMAN pipeline.
"""
from __future__ import annotations

import asyncio
import io
import logging
import re
import threading
from importlib.util import find_spec
from typing import AsyncIterator

from . import audio
from .base import DEFAULT_CAPS, Field

DEFAULT_VOICE = "en-GB-RyanNeural"
_LOGGER = logging.getLogger(__name__)
_voice_rows: list[dict] | None = None
_voice_lock = threading.Lock()
_fetching = False
_voice_callbacks: list = []


def _normalise_voice(row: dict) -> dict:
    """Keep only stable, display-safe metadata from the upstream voice row."""
    short = str(row.get("ShortName") or "").strip()
    locale = str(row.get("Locale") or "").strip()
    gender = str(row.get("Gender") or "").strip()
    friendly = str(row.get("FriendlyName") or short).strip()
    if not short or not re.fullmatch(r"[A-Za-z0-9-]{3,80}", short):
        raise ValueError("Invalid Edge TTS voice ID")
    label = " · ".join(part for part in (friendly, locale, gender) if part)
    return {"id": short, "locale": locale, "gender": gender,
            "name": friendly, "label": label}


async def _fetch_voice_rows() -> list[dict]:
    import edge_tts
    rows = await edge_tts.list_voices()
    result = []
    for row in rows or ():
        try:
            result.append(_normalise_voice(row))
        except (TypeError, ValueError):
            continue
    return sorted(result, key=lambda row: (row["locale"].casefold(),
                                            row["name"].casefold(),
                                            row["id"].casefold()))


def catalog(refresh: bool = False) -> list[dict]:
    """Return the service's real voice list, cached for this process."""
    global _voice_rows
    with _voice_lock:
        if _voice_rows is not None and not refresh:
            return [dict(row) for row in _voice_rows]
    rows = asyncio.run(_fetch_voice_rows())
    with _voice_lock:
        _voice_rows = rows
        return [dict(row) for row in rows]


def prefetch(on_ready=None) -> None:
    """Fetch off the caller thread and notify every waiting settings surface."""
    global _fetching
    with _voice_lock:
        ready = _voice_rows is not None
        if ready:
            start = False
            callbacks = [on_ready] if on_ready else []
        else:
            if on_ready:
                _voice_callbacks.append(on_ready)
            start = not _fetching
            if start:
                _fetching = True
    if ready:
        for callback in callbacks:
            try:
                callback()
            except Exception:
                pass
        return
    if not start:
        return

    def work():
        global _fetching
        try:
            catalog()
        except Exception as exc:
            # The provider is optional and network-backed. An unavailable
            # package/service should leave the UI in its explicit unavailable
            # state, not emit an uncaught daemon-thread traceback.
            _LOGGER.warning("Edge TTS voice catalogue unavailable: %s", exc)
        finally:
            with _voice_lock:
                _fetching = False
                callbacks = list(_voice_callbacks)
                _voice_callbacks.clear()
            for callback in callbacks:
                try:
                    callback()
                except Exception:
                    pass

    threading.Thread(target=work, daemon=True).start()


def choices_for(field_key: str) -> tuple:
    if field_key != "voice":
        return ()
    with _voice_lock:
        rows = list(_voice_rows or ())
    return tuple((row["id"], row["label"]) for row in rows)


def voice_details() -> tuple[dict, ...]:
    """Metadata for the currently cached catalogue, including language tags."""
    with _voice_lock:
        return tuple(dict(row) for row in (_voice_rows or ()))


def british_voice(rows: list[dict] | None = None) -> str:
    """Choose a currently published British voice, tolerating upstream ID changes.

    Keep Ryan as the preferred ID when Microsoft still publishes it. If the
    catalogue changes, prefer a British English male voice, then any en-GB
    voice. The final constant is only a last-resort offline fallback.
    """
    available_rows = catalog() if rows is None else list(rows)
    ids = {str(row.get("id") or "") for row in available_rows}
    if DEFAULT_VOICE in ids:
        return DEFAULT_VOICE
    british = [row for row in available_rows
               if str(row.get("locale") or "").casefold().startswith("en-gb")]
    british.sort(key=lambda row: (
        0 if str(row.get("gender") or "").casefold() == "male" else 1,
        str(row.get("name") or "").casefold(),
        str(row.get("id") or "").casefold(),
    ))
    if not british:
        raise RuntimeError("Microsoft Edge catalogue has no British English voice")
    return str(british[0]["id"])


# The region each language is normally heard in, so the same language sounds the same on the
# same catalogue instead of depending on which voice Microsoft listed first.
_PREFERRED_LOCALES = {
    "ar": "ar-eg", "de": "de-de", "el": "el-gr", "en": "en-gb", "es": "es-es",
    "fi": "fi-fi", "fr": "fr-fr", "he": "he-il", "hi": "hi-in", "id": "id-id",
    "it": "it-it", "ja": "ja-jp", "ko": "ko-kr", "nl": "nl-nl", "no": "nb-no",
    "pl": "pl-pl", "pt": "pt-br", "ru": "ru-ru", "sv": "sv-se", "th": "th-th",
    "tr": "tr-tr", "vi": "vi-vn", "zh": "zh-cn",
}


# What each of those regions is called, for a screen that has to say which voice will speak.
_REGION_NAMES = {
    "ar-ae": "the UAE", "ar-bh": "Bahrain", "ar-dz": "Algeria", "ar-eg": "Egypt",
    "ar-iq": "Iraq", "ar-jo": "Jordan", "ar-kw": "Kuwait", "ar-lb": "Lebanon",
    "ar-ly": "Libya", "ar-ma": "Morocco", "ar-om": "Oman", "ar-qa": "Qatar",
    "ar-sa": "Saudi Arabia", "ar-sy": "Syria", "ar-tn": "Tunisia", "ar-ye": "Yemen",
    "de-at": "Austria", "de-ch": "Switzerland", "de-de": "Germany", "el-gr": "Greece", "en-gb": "the United Kingdom",
    "es-es": "Spain", "fi-fi": "Finland", "fr-fr": "France", "he-il": "Israel",
    "hi-in": "India", "id-id": "Indonesia", "it-it": "Italy", "ja-jp": "Japan",
    "en-au": "Australia", "en-ca": "Canada", "en-ie": "Ireland", "en-in": "India",
    "en-nz": "New Zealand", "en-us": "the United States", "en-za": "South Africa",
    "es-mx": "Mexico", "es-ar": "Argentina", "es-co": "Colombia", "es-us": "the United States",
    "fr-ca": "Canada", "fr-be": "Belgium", "fr-ch": "Switzerland", "it-it": "Italy",
    "ko-kr": "South Korea", "nl-be": "Belgium", "nl-nl": "the Netherlands", "nb-no": "Norway",
    "pl-pl": "Poland", "pt-br": "Brazil", "ru-ru": "Russia", "sv-se": "Sweden",
    "th-th": "Thailand", "tr-tr": "Turkey", "vi-vn": "Vietnam", "zh-cn": "China",
}


def region_name(locale: str) -> str:
    """A region tag as a place a person recognises ("ar-eg" -> "Egypt"), or the tag itself."""
    tag = str(locale or "").strip().lower().replace("_", "-")
    return _REGION_NAMES.get(tag, tag.upper() if tag else "")


def preferred_locale(language: str) -> str:
    """The region this language is normally heard in, as a catalogue tag ("ar-eg"), or ""."""
    code = str(language or "").strip().lower().replace("_", "-").split("-")[0]
    return _PREFERRED_LOCALES.get(code, "")


def regions_for(language: str, rows: list[dict] | None = None) -> list[tuple[str, str]]:
    """Every region the catalogue publishes this language in, as (tag, place), preferred first.

    This is what makes a dialect a choice instead of a guess: Arabic is published as ar-EG,
    ar-SA and more, and the person picks the one they speak.
    """
    code = str(language or "").strip().lower().replace("_", "-").split("-")[0]
    if not (2 <= len(code) <= 3 and code.isalpha()):
        return []
    available_rows = catalog() if rows is None else list(rows)
    tags = []
    for row in available_rows:
        tag = str(row.get("locale") or "").strip().lower().replace("_", "-")
        if tag.split("-")[0] == code and tag not in tags:
            tags.append(tag)
    preferred = _PREFERRED_LOCALES.get(code, "")
    tags.sort(key=lambda tag: (0 if tag == preferred else 1, tag))
    return [(tag, region_name(tag)) for tag in tags]


GENDERS = ("male", "female")


def voice_for_language(language: str, rows: list[dict] | None = None, gender: str = "") -> str:
    """A published voice that speaks this language, or "" when the catalogue has none.

    Edge voices are one language each, so a language is honoured by picking the voice rather
    than by telling the voice anything. The order is fixed - the language's usual region first,
    then any region, then the name - so the same language always sounds the same.

    `gender` is the character's, not a preference: a man's assistant must not come out in a
    woman's voice. When the catalogue has no voice of that gender in that language this returns
    "" so the caller can say so, rather than handing back a voice that is simply wrong.
    """
    code = str(language or "").strip().lower().replace("_", "-").split("-")[0]
    if not (2 <= len(code) <= 3 and code.isalpha()):
        return ""
    available_rows = catalog() if rows is None else list(rows)
    asked = str(language or "").strip().lower().replace("_", "-")
    wanted = asked if len(asked.split("-")) >= 2 else ""
    matching = [row for row in available_rows
                if str(row.get("locale") or "").casefold().split("-")[0] == code]
    if wanted:
        # A dialect the catalogue publishes is honoured exactly; one it does not falls back to
        # the language rather than falling silent.
        regional = [row for row in matching
                    if str(row.get("locale") or "").casefold().replace("_", "-") == wanted]
        if regional:
            matching = regional
    if not matching:
        return ""
    wanted_gender = str(gender or "").strip().casefold()
    if wanted_gender in GENDERS:
        matching = [row for row in matching
                    if str(row.get("gender") or "").casefold() == wanted_gender]
        if not matching:
            return ""
    preferred = _PREFERRED_LOCALES.get(code, "")
    matching.sort(key=lambda row: (
        0 if preferred and str(row.get("locale") or "").casefold() == preferred else 1,
        0 if str(row.get("gender") or "").casefold() == "female" else 1,
        str(row.get("locale") or "").casefold(),
        str(row.get("name") or "").casefold(),
        str(row.get("id") or "").casefold(),
    ))
    return str(matching[0]["id"])


def voice_gender(voice_id: str, rows: list[dict] | None = None) -> str:
    """The gender of a voice id, as the catalogue publishes it, or "" when it is not known."""
    wanted = str(voice_id or "").strip().casefold()
    if not wanted:
        return ""
    for row in (catalog() if rows is None else list(rows)):
        if str(row.get("id") or "").casefold() == wanted:
            return str(row.get("gender") or "").casefold()
    return ""


class EdgeTTS:
    def __init__(self, cfg: dict):
        self.voice = str(cfg.get("voice") or DEFAULT_VOICE).strip()
        self.rate = str(cfg.get("rate") or "+0%")
        self.volume = str(cfg.get("volume") or "+0%")
        self.last_voice = ""
        self.caps = dict(DEFAULT_CAPS)
        self.caps["audio_out"] = True

    async def _sentence(self, text: str, voice: str, rate: str = "") -> bytes:
        import edge_tts
        communicator = edge_tts.Communicate(
            text, voice, rate=str(rate or self.rate), volume=self.volume,
        )
        data = bytearray()
        async for event in communicator.stream():
            if event.get("type") == "audio":
                data.extend(event.get("data") or b"")
        if not data:
            return b""
        return await asyncio.to_thread(_decode_mp3, bytes(data))

    async def speak(self, text: str, voice: str = "",
                    language: str = "", rate: str = "",
                    gender: str = "") -> AsyncIterator[bytes]:
        explicit = str(voice or "").strip()
        selected = explicit or str(self.voice or DEFAULT_VOICE).strip()
        # Voice IDs are provider-managed. Resolve the live catalogue before
        # every turn (cached after first fetch) so a previously saved ID that
        # Microsoft has retired cannot break speech at runtime.
        rows = await asyncio.to_thread(catalog)
        published_ids = {str(row.get("id") or "") for row in rows}
        if not explicit:
            # A voice chosen for the assistant's own language beats the process default; a
            # language the catalogue cannot speak leaves the default in place rather than
            # falling silent.
            spoken = voice_for_language(language, rows, gender)
            if spoken:
                selected = spoken
        if selected not in published_ids:
            selected = british_voice(rows)
        self.last_voice = selected
        if not re.fullmatch(r"[A-Za-z0-9-]{3,80}", selected):
            raise RuntimeError("Invalid Microsoft Edge voice ID")
        sentences = [part.strip() for part in re.split(r"(?<=[.!?؟。！？])\s*", text or "")
                     if part.strip()]
        # A speed chosen for this assistant is used when it is a rate this voice understands; the
        # configured default stands otherwise.
        chosen_rate = str(rate or "").strip()
        if chosen_rate and not re.fullmatch(r"[+-]\d{1,3}%", chosen_rate):
            chosen_rate = ""
        for sentence in sentences:
            pcm = await self._sentence(sentence, selected, chosen_rate)
            for piece in audio.chunk(pcm):
                yield piece

    def probe(self) -> tuple[bool, str]:
        if find_spec("edge_tts") is None:
            return False, "Install edge-tts to use Microsoft Edge voices."
        if find_spec("av") is None or find_spec("numpy") is None:
            return False, "Install audio dependencies: pip install av numpy."
        try:
            rows = catalog()
        except Exception as exc:
            return False, f"Voice catalogue unavailable: {type(exc).__name__}: {str(exc)[:100]}"
        return True, f"Microsoft Edge TTS ready · {len(rows)} voices · no API key"


def _decode_mp3(data: bytes) -> bytes:
    """Decode MP3 to the mono 24 kHz PCM contract used by the pipeline."""
    try:
        import av
    except ImportError as exc:
        raise RuntimeError("MP3 decoding needs PyAV: pip install av") from exc
    with av.open(io.BytesIO(data)) as container:
        resampler = av.AudioResampler(format="s16", layout="mono",
                                      rate=audio.SPEAKER_RATE)
        chunks = []
        for frame in container.decode(audio=0):
            for converted in resampler.resample(frame):
                chunks.append(converted.to_ndarray().reshape(-1))
        for converted in resampler.resample(None):
            chunks.append(converted.to_ndarray().reshape(-1))
    if not chunks:
        return b""
    import numpy as np
    return np.concatenate(chunks).astype("<i2").tobytes()


def _make(cfg: dict) -> EdgeTTS:
    return EdgeTTS(cfg)


PROVIDER = {
    "id": "edge_tts",
    "kind": "tts",
    "label": "Microsoft Edge TTS",
    "hint": "Hundreds of multilingual online voices · no API key · includes British English",
    "requires": ("edge_tts", "av", "numpy"),
    "install": "edge-tts av numpy",
    "catalog": (
        {"id": "edge_tts", "label": "Microsoft Edge voices",
         "note": "online · no API key · multilingual · dynamic voice list",
         "local": False, "no_key": True, "values": {}},
    ),
    "needs": (
        Field("voice", "Voice", kind="choice", choices=(), required=False,
              default=DEFAULT_VOICE, hint="Choose a locale-specific voice; en-GB is British English"),
        Field("rate", "Speed", kind="text", default="+0%", required=False,
              advanced=True, hint="For example +10% or -5%"),
        Field("volume", "Volume", kind="text", default="+0%", required=False,
              advanced=True, hint="For example +10% or -5%"),
    ),
    "caps": {"audio_out": True},
    "factory": _make,
}


def available() -> bool:
    return (find_spec("edge_tts") is not None
            and find_spec("av") is not None
            and find_spec("numpy") is not None)
