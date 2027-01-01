"""How the assistants' names are written when a voice has to say them.

A reader given "ألفريد" says "al-fa-reed" - the Arabic word for "the unique one" - because that is
what those letters spell. A reader given "ALFRED" in an Arabic sentence tries to spell it out. The
name has to be written the way it is said, with the marks that force the reading, and that writing
belongs in one place so it can be changed once when Ahmed picks the spelling he likes.

English is left alone: an English voice reading "Alfred" says it correctly, and rewriting it to
Arabic letters would break that. Only the language being spoken decides.

A name that is not in the table is passed through unchanged and reported, so a missing name is
noticed instead of being read wrongly in silence.
"""
from __future__ import annotations

import re

# The writing each name gets when an Arabic voice says it. One place, one line to change.
SPOKEN_ARABIC = {
    "alfred": "أَلْفْرِد",
    "jarvis": "جَارْفِيس",
    "edith": "إِيدِيث",
    "friday": "فْرَايْدِي",
    "ultron": "أَلْتْرُون",
    "vision": "ڤِيجِن",
    "karen": "كَارِين",
}

# The shapes a name can arrive in: its display name ("ALFRED"), a capitalised one ("Alfred"), and
# the plain Arabic spelling somebody typed ("ألفريد").
_LATIN = re.compile(r"\b(" + "|".join(SPOKEN_ARABIC) + r")\b", re.IGNORECASE)
_PLAIN_ARABIC = {
    "ألفريد": "أَلْفْرِد",
    "الفريد": "أَلْفْرِد",
    "جارفيس": "جَارْفِيس",
    "إديث": "إِيدِيث",
    "اديث": "إِيدِيث",
    "فرايدي": "فْرَايْدِي",
    "ألترون": "أَلْتْرُون",
    "الترون": "أَلْتْرُون",
    "فيجن": "ڤِيجِن",
    "كارين": "كَارِين",
}
_PLAIN = re.compile("|".join(sorted(_PLAIN_ARABIC, key=len, reverse=True)))

# Latin words left in an Arabic sentence that no entry covers - worth saying out loud in the log.
_LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'’-]{1,}")


def is_arabic(language: str) -> bool:
    return str(language or "").strip().lower().replace("_", "-").split("-")[0] == "ar"


def for_speech(text: str, language: str = "") -> str:
    """The text as the voice should be given it: names written the way they are said.

    Anything that is not Arabic is returned untouched, because rewriting a name to Arabic letters
    is only right for a voice that is speaking Arabic.
    """
    words = str(text or "")
    if not words or not is_arabic(language):
        return words

    def latin_name(match):
        return SPOKEN_ARABIC.get(match.group(1).casefold(), match.group(0))

    written = _LATIN.sub(latin_name, words)
    return _PLAIN.sub(lambda match: _PLAIN_ARABIC.get(match.group(0), match.group(0)), written)


def uncovered(text: str, language: str = "") -> list[str]:
    """Latin words left in an Arabic sentence that no entry covers, in the order they appear."""
    if not is_arabic(language):
        return []
    found = []
    for match in _LATIN_WORD.finditer(str(text or "")):
        word = match.group(0)
        if word.casefold() not in SPOKEN_ARABIC and word not in found:
            found.append(word)
    return found
