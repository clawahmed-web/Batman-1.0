"""What works without internet, said plainly instead of discovered by failing.

The matrix asks the app to be clear about what works locally and what needs the
network. Guessing is what makes an offline app feel broken: a feature that quietly
needs the internet looks like a bug when the connection is gone.

The rules:

* every feature the app offers is named once, here, with what it needs: nothing
  (``local``), the network (``internet``), or either with less (``mixed``);
* a report for the current state splits the features into what works, what is blocked
  and what works with less, so a screen can show it and a person can decide;
* a feature that is not named is reported as unknown, never guessed as local;
* the list is data, not prose: the interface turns it into words, so the same answer
  is given in every language.
"""
from __future__ import annotations

LOCAL = "local"
INTERNET = "internet"
MIXED = "mixed"
NEEDS = (LOCAL, INTERNET, MIXED)

#: Feature name -> what it needs. Keep the names stable: screens and tests use them.
FEATURES = {
    "chat_with_local_model": LOCAL,
    "chat_with_cloud_model": INTERNET,
    "memory_and_history": LOCAL,
    "files_and_projects": LOCAL,
    "voice_and_wake_word": LOCAL,
    "camera_vision": LOCAL,
    "workflow_automation": LOCAL,
    "installer_and_repair": LOCAL,
    "secrets_vault": LOCAL,
    "backup_and_restore": LOCAL,
    "web_search": INTERNET,
    "phone_pairing": INTERNET,
    "cloud_sync": INTERNET,
    "app_updates": INTERNET,
    "weather_and_news": INTERNET,
    "message_delivery": MIXED,
    "calendar_sync": MIXED,
    "model_download": INTERNET,
}


class OfflineReportError(RuntimeError):
    """A feature was asked about without being named, or named with no need."""


def needs(feature: str) -> str:
    """What one feature needs, or an error naming it - never a guess."""
    try:
        value = FEATURES[feature]
    except KeyError as exc:
        raise OfflineReportError(f"no feature is named {feature}") from exc
    if value not in NEEDS:
        raise OfflineReportError(f"{feature} is listed as {value!r}, which is not a known need")
    return value


def report(online: bool) -> dict:
    """What works right now: works, works with less, and blocked."""
    works, degraded, blocked = [], [], []
    for feature in sorted(FEATURES):
        value = FEATURES[feature]
        if value == LOCAL:
            works.append(feature)
        elif value == INTERNET:
            (works if online else blocked).append(feature)
        else:  # MIXED
            (works if online else degraded).append(feature)
    return {"online": bool(online), "works": works, "degraded": degraded,
            "blocked": blocked, "total": len(FEATURES)}


def summary(online: bool) -> str:
    """One line for a status bar, in numbers rather than promises."""
    body = report(online)
    if body["online"]:
        return (f"{len(body['works'])} of {body['total']} features work now, "
                f"{len(body['degraded'])} work with less without a connection.")
    return (f"Offline: {len(body['works'])} of {body['total']} features work, "
            f"{len(body['degraded'])} work with less, {len(body['blocked'])} need the internet.")
