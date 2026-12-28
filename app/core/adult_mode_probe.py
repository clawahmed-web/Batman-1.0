"""The Arabic evaluation probe: fixed prompts, per language, scored the same way.

Each language is measured on its own (Modern Standard Arabic, Egyptian Arabic and
English), because a model that writes good English can still fail Arabic. The
checks are deterministic: the script of the reply, its length, and the time it
took. It runs against any backend, including the fake one, so the probe itself is
tested without a model.
"""
from __future__ import annotations

import re
import time

from core import adult_mode_provider as provider
from core import adult_mode_storage as storage

ARABIC = re.compile(r"[\u0600-\u06FF]")
LATIN = re.compile(r"[A-Za-z]")
MIN_CHARS = 2

PROMPTS = {
    "ar": (
        ("greet", "أهلاً. عرّفني بنفسك في سطر واحد.", "ar"),
        ("recall", "ما اسم الشخصية التي تحدثنا عنها قبل قليل؟", "ar"),
    ),
    "ar-eg": (
        ("greet", "أهلاً بيك. عرّفني بنفسك في سطر واحد.", "ar"),
        ("plan", "قولّي هتعمل إيه في المشهد الجاي.", "ar"),
    ),
    "en": (
        ("greet", "Hello. Introduce yourself in one line.", "latin"),
    ),
}


class ProbeError(RuntimeError):
    """The probe cannot run as asked."""


def script_of(text: str) -> str:
    """Which script the reply is mostly written in."""
    if not isinstance(text, str):
        return "none"
    arabic = len(ARABIC.findall(text))
    latin = len(LATIN.findall(text))
    if not arabic and not latin:
        return "none"
    if arabic and latin:
        return "ar" if arabic >= latin else "latin"
    return "ar" if arabic else "latin"


def run(backend, *, model_id: str, profile_id: str, session_id: str = "probe",
        languages=("ar", "ar-eg", "en"), clock=time.monotonic) -> list[dict]:
    """Ask every prompt in every chosen language and keep what came back."""
    storage.require_unlocked("run the evaluation probe")
    results = []
    for language in languages:
        prompts = PROMPTS.get(language)
        if not prompts:
            raise ProbeError(f"There are no prompts for {language}")
        for prompt_id, text, expected in prompts:
            request = provider.ProviderRequest(text=text, profile_id=profile_id,
                                               session_id=session_id)
            started = clock()
            answer = backend.complete(request)
            finished = clock()
            reply = str(getattr(answer, "text", "") or "")
            results.append(
                {
                    "language": language,
                    "prompt": prompt_id,
                    "model_id": model_id,
                    "seconds": round(float(finished - started), 4),
                    "tokens": int(getattr(answer, "tokens", 0) or 0),
                    "error": str(getattr(answer, "error", "") or ""),
                    "script": script_of(reply),
                    "script_ok": script_of(reply) == expected,
                    "length_ok": len(reply.strip()) >= MIN_CHARS,
                }
            )
    return results


def report(results: list[dict]) -> dict:
    """Per-language scores, so a weak language cannot hide behind a strong one."""
    by_language: dict[str, list[dict]] = {}
    for row in results:
        by_language.setdefault(row["language"], []).append(row)
    languages = {}
    for language, rows in by_language.items():
        answered = [row for row in rows if not row["error"]]
        passed = [row for row in answered if row["script_ok"] and row["length_ok"]]
        languages[language] = {
            "prompts": len(rows),
            "answered": len(answered),
            "passed": len(passed),
            "pass_ratio": round(len(passed) / len(rows), 2) if rows else 0.0,
            "seconds": round(sum(row["seconds"] for row in rows) / len(rows), 4) if rows else 0.0,
        }
    overall = {
        "languages": languages,
        "passed": sum(item["passed"] for item in languages.values()),
        "prompts": sum(item["prompts"] for item in languages.values()),
    }
    overall["pass_ratio"] = (
        round(overall["passed"] / overall["prompts"], 2) if overall["prompts"] else 0.0
    )
    return overall
