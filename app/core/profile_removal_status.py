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
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError):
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


def list_pending_profile_removals(
    profiles_path: Path,
    avatar_root: Path,
    registered_profile_ids,
) -> dict:
    """Return a read-only, fail-closed inventory of removal journals.

    Journal filenames are the discovery boundary. Records are never repaired,
    replayed, unlinked, or otherwise changed by this function.
    """
    import os
    import re
    import stat

    profiles_file = Path(profiles_path)
    journal_root = profiles_file.parent
    avatar_root = Path(avatar_root).expanduser().absolute()
    registered = frozenset(
        value for value in registered_profile_ids
        if isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", value)
    )
    try:
        avatar_root_info = avatar_root.lstat()
        avatar_root_safe = stat.S_ISDIR(avatar_root_info.st_mode) and not stat.S_ISLNK(avatar_root_info.st_mode)
    except FileNotFoundError:
        avatar_root_safe = True
    except OSError:
        avatar_root_safe = False

    allowed_states = {
        "prepared",
        "sessions_archived_and_tombstoned",
        "profile_data_staged",
        "registry_removed_cleanup_pending",
        "rollback_incomplete",
    }
    filename_pattern = re.compile(r"^\.profile-removal-([a-z][a-z0-9_-]{0,31})\.json$")
    quarantine_pattern = re.compile(r"^\.profile-removal-([a-z][a-z0-9_-]{0,31})-[a-f0-9]{32}\.pending$")

    try:
        root_info = journal_root.lstat()
        if not stat.S_ISDIR(root_info.st_mode):
            return {"items": [], "scan_problem": "journal_directory_not_regular"}
        entries = sorted(journal_root.iterdir(), key=lambda item: item.name)
    except FileNotFoundError:
        return {"items": [], "scan_problem": ""}
    except OSError:
        return {"items": [], "scan_problem": "journal_directory_unavailable"}

    items = []
    for path in entries:
        match = filename_pattern.fullmatch(path.name)
        if not match:
            continue
        profile_id = match.group(1)
        item = {
            "profile_id": profile_id,
            "journal_path": str(path),
            "registry_present": profile_id in registered,
            "journal_state": "",
            "display_name": "",
            "archived_conversation_count": 0,
            "quarantine_path": "",
            "quarantine_status": "not_recorded",
            "review_status": "review_required",
            "problem": "",
        }
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                item["problem"] = "journal_not_regular_file"
                item["journal_review_status"] = "manual_review_required"
                item["review_status"] = "manual_review_required"
                items.append(item)
                continue
            if info.st_size > 1024 * 1024:
                item["problem"] = "journal_too_large"
                item["journal_review_status"] = "manual_review_required"
                item["review_status"] = "manual_review_required"
                items.append(item)
                continue
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(path, flags)
            try:
                opened_info = os.fstat(descriptor)
                latest_info = path.lstat()
                if (
                    not stat.S_ISREG(opened_info.st_mode)
                    or stat.S_ISLNK(latest_info.st_mode)
                    or (info.st_ino and opened_info.st_ino != info.st_ino)
                    or (info.st_dev and opened_info.st_dev != info.st_dev)
                    or opened_info.st_size > 1024 * 1024
                ):
                    raise ValueError("journal_changed_during_inspection")
                with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
                    descriptor = -1
                    loaded = json.load(stream)
            finally:
                if descriptor >= 0:
                    os.close(descriptor)
            if not isinstance(loaded, dict):
                raise ValueError("journal_root_not_object")
            if (
                type(loaded.get("schema_version")) is not int
                or loaded.get("schema_version") != 1
                or loaded.get("profile_id") != profile_id
            ):
                raise ValueError("journal_identity_invalid")
            state = loaded.get("state")
            if not isinstance(state, str) or state not in allowed_states:
                raise ValueError("journal_state_unsupported")
            display_name = loaded.get("display_name", "")
            if not isinstance(display_name, str):
                raise ValueError("journal_display_name_invalid")
            archived_ids = loaded.get("archived_session_ids", [])
            if (
                not isinstance(archived_ids, list)
                or any(not isinstance(value, str) or not value for value in archived_ids)
                or len(archived_ids) > 100000
                or len(set(archived_ids)) != len(archived_ids)
            ):
                raise ValueError("journal_archive_inventory_invalid")

            item["journal_state"] = state
            item["display_name"] = display_name[:160]
            item["archived_conversation_count"] = len(archived_ids)
            quarantine_value = loaded.get("avatar_quarantine")
            if quarantine_value is None:
                item["quarantine_status"] = "not_recorded"
            elif not isinstance(quarantine_value, str) or not quarantine_value:
                item["problem"] = "quarantine_path_invalid"
                item["quarantine_status"] = "path_invalid"
            else:
                quarantine = Path(quarantine_value).absolute()
                if (
                    not avatar_root_safe
                    or os.path.normcase(str(quarantine.parent)) != os.path.normcase(str(avatar_root))
                    or not quarantine_pattern.fullmatch(quarantine.name)
                    or not quarantine.name.startswith(f".profile-removal-{profile_id}-")
                ):
                    item["problem"] = "quarantine_root_or_path_unsafe"
                    item["quarantine_status"] = "path_invalid"
                else:
                    item["quarantine_path"] = str(quarantine)
                    try:
                        quarantine_info = quarantine.lstat()
                    except FileNotFoundError:
                        item["quarantine_status"] = "missing"
                    except OSError:
                        item["quarantine_status"] = "unavailable"
                    else:
                        if stat.S_ISDIR(quarantine_info.st_mode):
                            item["quarantine_status"] = "present_directory"
                        elif stat.S_ISLNK(quarantine_info.st_mode):
                            item["quarantine_status"] = "present_symlink"
                        else:
                            item["quarantine_status"] = "unsupported_entry"
                            item["problem"] = "quarantine_entry_unsupported"

            if item["problem"]:
                item["review_status"] = "manual_review_required"
            elif state == "registry_removed_cleanup_pending" and not item["registry_present"]:
                item["review_status"] = "committed_cleanup_review"
            elif state == "rollback_incomplete" and item["registry_present"]:
                item["review_status"] = "rollback_review"
            else:
                item["review_status"] = "state_review_required"
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
            item["problem"] = "journal_unreadable_or_invalid"
            item["review_status"] = "manual_review_required"
        items.append(item)

    return {"items": items, "scan_problem": ""}
