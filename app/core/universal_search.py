"""One search box over conversations, files and projects - without leaking the mode.

The matrix asks for a universal search. The hard part is not matching words: it is that
one box is now looking at everything at once, and one of the things it can look at is the
explicit mode's own records, which must never turn up in an ordinary search.

The rules:

* every result says where it came from, so a match is never a mystery;
* a search with no words is refused rather than answered with everything;
* all the words have to be there, in the title or the text, and a title match counts for
  more than a body match;
* Arabic is matched the way it is written in practice: the short vowels and the different
  forms of alef and yaa do not decide whether a word is found;
* the mode's records are kept out of the ordinary scope, always - and reachable only when
  the caller asks for that scope and the mode is unlocked;
* finding nothing is said plainly, and is not the same as a search that could not run.
"""
from __future__ import annotations

import re
import unicodedata

from core import adult_mode_storage as storage

NORMAL = "normal"
PRIVATE = "private"
SCOPES = (NORMAL, PRIVATE)
PRIVATE_SOURCE = "explicit"

MAX_RESULTS = 50
SNIPPET = 120

_DIACRITICS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")
_WORD = re.compile(r"[^\w\u0600-\u06FF]+", re.UNICODE)


class SearchError(RuntimeError):
    """The search cannot run as asked."""


def normalise(text: str) -> str:
    """Lower case, without the Arabic marks that change spelling but not meaning."""
    text = unicodedata.normalize("NFKC", str(text or "")).lower()
    text = _DIACRITICS.sub("", text)
    for source, target in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ئ", "ي"),
                           ("ؤ", "و"), ("ة", "ه")):
        text = text.replace(source, target)
    return text


def words(text: str) -> list:
    return [word for word in _WORD.split(normalise(text)) if word]


def _record(record: dict) -> dict:
    for field in ("source", "id", "title"):
        if not str(record.get(field) or "").strip():
            raise SearchError(f"a record needs a {field}")
    return record


def _matches(record: dict, wanted: list) -> dict | None:
    title = normalise(record.get("title", ""))
    body = normalise(record.get("text", ""))
    in_title = 0
    for word in wanted:
        if word not in title and word not in body:
            return None
        if word in title:
            in_title += 1
    return {"in_title": in_title}


def search(records, query: str, *, scope: str = NORMAL, limit: int = 20) -> dict:
    """Search the records the caller may see, and say what was searched."""
    if scope not in SCOPES:
        raise SearchError(f"{scope!r} is not a scope to search in")
    wanted = words(query)
    if not wanted:
        raise SearchError("a search needs at least one word")
    if scope == PRIVATE:
        storage.require_unlocked("search")
    allowed = []
    kept_out = 0
    for record in records:
        record = _record(record)
        is_private = (record["source"] == PRIVATE_SOURCE
                      or bool(record.get("private")))
        if is_private and scope != PRIVATE:
            kept_out += 1
            continue
        allowed.append(record)
    hits = []
    for record in allowed:
        scored = _matches(record, wanted)
        if scored is None:
            continue
        hits.append({
            "source": record["source"],
            "id": record["id"],
            "title": record["title"],
            "snippet": _snippet(record.get("text", ""), wanted),
            "in_title": scored["in_title"],
            "updated": record.get("updated", ""),
        })
    hits.sort(key=lambda hit: (-hit["in_title"], hit["title"]))
    return {
        "query": query,
        "scope": scope,
        "results": hits[:max(0, int(limit))],
        "found": len(hits),
        "kept_out": kept_out,
        "note": None if hits else "nothing matched those words",
    }


def _snippet(text: str, wanted: list) -> str:
    text = str(text or "")
    if not text:
        return ""
    normalised = normalise(text)
    position = len(text)
    for word in wanted:
        index = normalised.find(word)
        if index >= 0:
            position = min(position, index)
    if position == len(text):
        return text[:SNIPPET]
    start = max(0, position - 30)
    return text[start:start + SNIPPET]


def visible_ids(records, query, *, scope: str = NORMAL, limit: int = MAX_RESULTS) -> dict:
    """Which record ids a typed query keeps, and the one line to show about it.

    This is what a search box needs and nothing more: the ids of the rows that stay on screen and
    the sentence under the box. An empty box keeps everything and says nothing; a box holding only
    punctuation is refused rather than answered with everything.
    """
    records = list(records or ())
    if not str(query or "").strip():
        return {"ids": [record.get("id") for record in records], "note": "", "all": True,
                "found": len(records), "kept_out": 0}
    try:
        result = search(records, query, scope=scope, limit=limit)
    except SearchError as exc:
        return {"ids": [], "note": f"البحث مش ممكن: {exc}", "all": False, "found": 0,
                "kept_out": 0, "error": True}
    note = f"{result['found']} مطابق من {len(records)}"
    if result["kept_out"]:
        note += f" · {result['kept_out']} من الجانب الخاص مش في البحث"
    if not result["found"]:
        note = "مفيش حاجة مطابقة للكلمات دي"
    return {"ids": [hit["id"] for hit in result["results"]], "note": note, "all": False,
            "found": result["found"], "kept_out": result["kept_out"], "error": False}
