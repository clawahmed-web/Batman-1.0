"""Read-only classification of interrupted assistant-profile removals."""
from __future__ import annotations

import json
from pathlib import Path


def inspect_profile_removal(profile_exists: bool, journal_path: Path) -> dict:
    """Classify removal state without attempting recovery or mutating any file.

    Registry absence is authoritative that removal committed. A surviving
    journal is surfaced for operator review, never replayed from this helper.
    """
    path = Path(journal_path)
    record = None
    journal_problem = None
    if path.is_symlink():
        journal_problem = "journal_symlink"
    elif path.exists():
        if not path.is_file():
            journal_problem = "journal_not_regular_file"
        else:
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(loaded, dict):
                    raise ValueError("journal root is not an object")
                record = loaded
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
                journal_problem = "journal_unreadable"

    if profile_exists:
        state = (record or {}).get("state")
        if state == "rollback_incomplete":
            outcome = "rollback_review_required"
        elif record is not None:
            outcome = "profile_retained_review_required"
        else:
            outcome = "removal_failed_profile_retained"
    elif record is not None or journal_problem:
        outcome = "removal_committed_review_required"
    else:
        outcome = "removal_committed"
    return {
        "outcome": outcome,
        "journal_path": str(path) if path.exists() or path.is_symlink() else "",
        "journal_state": (record or {}).get("state", ""),
        "journal_problem": journal_problem or "",
    }
