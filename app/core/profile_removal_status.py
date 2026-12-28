"""Read-only classification of interrupted assistant-profile removals."""
from __future__ import annotations

import hashlib
import json
import os
import stat
import shutil
from pathlib import Path

from core.path_safety import directory_chain_snapshot as _directory_chain_snapshot
from core.path_safety import directory_chain_unchanged as _directory_chain_unchanged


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



def recovery_review_guidance(item: dict, *, recursive_cleanup_supported: bool | None = None) -> dict:
    """Describe a safe next step for a journal row; never perform recovery."""
    if recursive_cleanup_supported is None:
        recursive_cleanup_supported = bool(
            getattr(shutil.rmtree, "avoids_symlink_attacks", False)
        )
    result = {
        "cleanup_capability": (
            "descriptor_safe_recursive_cleanup_available"
            if recursive_cleanup_supported else
            "descriptor_safe_recursive_cleanup_unavailable"
        ),
        "recommended_action": "manual_review",
        "recommended_action_detail": (
            "Inspect the journal and filesystem state before taking any action. "
            "This screen does not modify files or retry recovery."
        ),
    }
    if item.get("problem") or item.get("review_status") in {
        "manual_review_required", "archive_evidence_not_inspected",
        "archive_evidence_unreadable", "archive_evidence_ambiguous",
        "archive_evidence_incomplete",
    }:
        return result
    if item.get("registry_present"):
        result["recommended_action_detail"] = (
            "The assistant still exists in the registry. Do not retry committed cleanup; "
            "review the rollback or retained-profile state first."
        )
        return result
    if item.get("journal_state") != "registry_removed_cleanup_pending":
        return result
    quarantine = item.get("quarantine_status")
    if quarantine == "missing":
        result["recommended_action"] = "recovery_can_finalize_missing_quarantine"
        result["recommended_action_detail"] = (
            "The registry removal is committed and the recorded quarantine is already absent. "
            "The recovery service can verify and finalize the stale journal; this screen will not do so."
        )
    elif quarantine == "present_directory" and recursive_cleanup_supported:
        result["recommended_action"] = "retry_recovery_on_this_platform"
        result["recommended_action_detail"] = (
            "The quarantine remains present and this runtime advertises descriptor-safe recursive cleanup. "
            "Retry through the recovery service, not from this read-only screen."
        )
    elif quarantine == "present_directory":
        result["recommended_action"] = "retain_and_retry_on_supported_platform"
        result["recommended_action_detail"] = (
            "The quarantine remains intact, but this runtime does not advertise descriptor-safe recursive cleanup. "
            "Keep the journal and data; retry on a platform/runtime that provides that capability."
        )
    elif quarantine == "not_recorded":
        result["recommended_action_detail"] = (
            "No quarantine path was recorded. Review the journal and archive evidence manually; "
            "do not infer that avatar data was removed."
        )
    else:
        result["recommended_action_detail"] = (
            "The quarantine entry is not a normal directory or is unavailable. "
            "Do not retry destructive cleanup; inspect the path and journal manually."
        )
    return result



def recovery_retry_preflight(item: dict, expected_snapshot: dict) -> dict:
    """Validate a freshly scanned row against the row the user confirmed.

    This is a pure gate only. The lifecycle service repeats all filesystem and
    registry checks immediately before mutation.
    """
    if not isinstance(item, dict) or not isinstance(expected_snapshot, dict):
        return {"allowed": False, "reason": "invalid_review_snapshot"}
    keys = (
        "profile_id", "journal_path", "journal_fingerprint", "journal_state", "quarantine_path",
        "quarantine_status", "archive_evidence_status",
        "archive_verified_count", "archive_missing_count", "archive_ambiguous_count",
        "archived_conversation_count", "registry_present",
    )
    if any(item.get(key) != expected_snapshot.get(key) for key in keys):
        return {"allowed": False, "reason": "review_state_changed"}
    if item.get("problem") or item.get("registry_present"):
        return {"allowed": False, "reason": "manual_review_required"}
    if item.get("journal_state") != "registry_removed_cleanup_pending":
        return {"allowed": False, "reason": "journal_not_committed"}
    if item.get("archive_evidence_status") != "verified":
        return {"allowed": False, "reason": "archive_evidence_not_verified"}
    action = item.get("recommended_action")
    if action == "retry_recovery_on_this_platform":
        if item.get("cleanup_capability") != "descriptor_safe_recursive_cleanup_available":
            return {"allowed": False, "reason": "cleanup_capability_unavailable"}
        if item.get("quarantine_status") != "present_directory":
            return {"allowed": False, "reason": "quarantine_state_changed"}
    elif action == "recovery_can_finalize_missing_quarantine":
        if item.get("quarantine_status") != "missing":
            return {"allowed": False, "reason": "quarantine_state_changed"}
    else:
        return {"allowed": False, "reason": "manual_review_required"}
    return {"allowed": True, "reason": "fresh_review_matches"}

def _inspect_archive_evidence(archive_store, profile_id: str, archived_ids: list[str]) -> dict:
    """Match journal IDs to decoded archive records without mutating either store.

    "verified" means the archive store decoded one record with the expected
    profile/session identity. It is not a cryptographic integrity assertion.
    """
    if archive_store is None:
        return {
            "archive_evidence_status": "not_initialized",
            "archive_verified_count": None,
            "archive_missing_count": None,
            "archive_ambiguous_count": None,
            "archive_evidence_problem": "",
        }
    try:
        records = archive_store.list_archives(profile_id=profile_id)
        counts = {}
        foreign_ids = set()
        scope_violation = False
        for record in records:
            session = getattr(record, "session", None)
            session_id = getattr(session, "session_id", None)
            owner_id = getattr(session, "profile_id", None)
            if not isinstance(session_id, str) or not session_id:
                raise ValueError("archive_record_identity_invalid")
            if owner_id != profile_id:
                if session_id in archived_ids:
                    foreign_ids.add(session_id)
                else:
                    scope_violation = True
                continue
            counts[session_id] = counts.get(session_id, 0) + 1
    except Exception as exc:
        return {
            "archive_evidence_status": "unreadable",
            "archive_verified_count": None,
            "archive_missing_count": None,
            "archive_ambiguous_count": None,
            "archive_evidence_problem": type(exc).__name__,
        }

    verified = sum(1 for session_id in archived_ids if counts.get(session_id) == 1 and session_id not in foreign_ids)
    missing = sum(1 for session_id in archived_ids if counts.get(session_id, 0) == 0 and session_id not in foreign_ids)
    ambiguous = sum(1 for session_id in archived_ids if counts.get(session_id, 0) > 1 or session_id in foreign_ids)
    if scope_violation:
        ambiguous += 1
    if ambiguous:
        status = "ambiguous"
        problem = "archive_profile_scope_violation" if scope_violation else "duplicate_or_foreign_archive_identity"
    elif missing:
        status = "partial"
        problem = "archive_records_missing"
    else:
        status = "verified"
        problem = ""
    return {
        "archive_evidence_status": status,
        "archive_verified_count": verified,
        "archive_missing_count": missing,
        "archive_ambiguous_count": ambiguous,
        "archive_evidence_problem": problem,
    }


def list_pending_profile_removals(
    profiles_path: Path,
    avatar_root: Path,
    registered_profile_ids,
    *,
    archive_store=None,
) -> dict:
    """Return a read-only, fail-closed inventory of removal journals.

    Journal filenames are the discovery boundary. Records are never repaired,
    replayed, unlinked, or otherwise changed by this function.
    """
    import os
    import re
    import stat

    profiles_file = Path(profiles_path)
    journal_root = profiles_file.parent.absolute()
    avatar_root = Path(avatar_root).expanduser().absolute()
    journal_chain = _directory_chain_snapshot(journal_root)
    avatar_chain = _directory_chain_snapshot(avatar_root)
    if journal_chain is None:
        return {"items": [], "scan_problem": "journal_directory_not_regular"}
    avatar_root_safe = avatar_chain is not None
    registered = frozenset(
        value for value in registered_profile_ids
        if isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", value)
    )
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
        if not _directory_chain_unchanged(journal_root, journal_chain):
            return {"items": [], "scan_problem": "journal_directory_not_regular"}
        entries = sorted(journal_root.iterdir(), key=lambda item: item.name)
        if not _directory_chain_unchanged(journal_root, journal_chain):
            return {"items": [], "scan_problem": "journal_directory_not_regular"}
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
            "journal_fingerprint": "",
            "registry_present": profile_id in registered,
            "journal_state": "",
            "display_name": "",
            "archived_conversation_count": 0,
            "archive_evidence_status": "not_initialized",
            "archive_verified_count": None,
            "archive_missing_count": None,
            "archive_ambiguous_count": None,
            "archive_evidence_problem": "",
            "quarantine_path": "",
            "quarantine_status": "not_recorded",
            "journal_review_status": "review_required",
            "review_status": "review_required",
            "problem": "",
        }
        try:
            if not _directory_chain_unchanged(journal_root, journal_chain):
                item["problem"] = "journal_directory_changed_during_inspection"
                item["journal_review_status"] = "manual_review_required"
                item["review_status"] = "manual_review_required"
                items.append(item)
                continue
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
                if not _directory_chain_unchanged(journal_root, journal_chain):
                    raise ValueError("journal_directory_changed_during_inspection")
            finally:
                if descriptor >= 0:
                    os.close(descriptor)
            if not isinstance(loaded, dict):
                raise ValueError("journal_root_not_object")
            item["journal_fingerprint"] = hashlib.sha256(
                json.dumps(loaded, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            ).hexdigest()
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
            item.update(_inspect_archive_evidence(archive_store, profile_id, archived_ids))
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
                    or not _directory_chain_unchanged(avatar_root, avatar_chain)
                    or os.path.normcase(str(quarantine.parent)) != os.path.normcase(str(avatar_root))
                    or not quarantine_pattern.fullmatch(quarantine.name)
                    or not quarantine.name.startswith(f".profile-removal-{profile_id}-")
                ):
                    item["problem"] = "quarantine_root_or_path_unsafe"
                    item["quarantine_status"] = "path_invalid"
                else:
                    item["quarantine_path"] = str(quarantine)
                    if not _directory_chain_unchanged(avatar_root, avatar_chain):
                        item["problem"] = "quarantine_root_changed_during_inspection"
                        item["quarantine_status"] = "path_invalid"
                    else:
                        try:
                            quarantine_info = quarantine.lstat()
                        except FileNotFoundError:
                            item["quarantine_status"] = "missing"
                        except OSError:
                            item["quarantine_status"] = "unavailable"
                        else:
                            if not _directory_chain_unchanged(avatar_root, avatar_chain):
                                item["quarantine_status"] = "path_invalid"
                                item["problem"] = "quarantine_root_changed_during_inspection"
                            elif stat.S_ISDIR(quarantine_info.st_mode):
                                item["quarantine_status"] = "present_directory"
                            elif stat.S_ISLNK(quarantine_info.st_mode):
                                item["quarantine_status"] = "present_symlink"
                            else:
                                item["quarantine_status"] = "unsupported_entry"
                                item["problem"] = "quarantine_entry_unsupported"

            if item["problem"]:
                item["journal_review_status"] = "manual_review_required"
            elif state == "registry_removed_cleanup_pending" and not item["registry_present"]:
                item["journal_review_status"] = "committed_cleanup_review"
            elif state == "rollback_incomplete" and item["registry_present"]:
                item["journal_review_status"] = "rollback_review"
            else:
                item["journal_review_status"] = "state_review_required"

            if item["problem"]:
                item["review_status"] = "manual_review_required"
            elif item["archive_evidence_status"] == "unreadable":
                item["review_status"] = "archive_evidence_unreadable"
            elif item["archive_evidence_status"] == "ambiguous":
                item["review_status"] = "archive_evidence_ambiguous"
            elif item["archive_evidence_status"] == "partial":
                item["review_status"] = "archive_evidence_incomplete"
            elif item["archive_evidence_status"] == "not_initialized":
                item["review_status"] = "archive_evidence_not_inspected"
            else:
                item["review_status"] = item["journal_review_status"]
            item.update(recovery_review_guidance(item))
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
            item["problem"] = "journal_unreadable_or_invalid"
            item["journal_review_status"] = "manual_review_required"
            item["review_status"] = "manual_review_required"
        items.append(item)

    return {"items": items, "scan_problem": ""}
