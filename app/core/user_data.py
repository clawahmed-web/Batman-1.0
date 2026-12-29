"""What belongs to the user, and what an update may never touch.

An install folder holds two kinds of file. The payload is ours: it comes out of the
installer and a newer version replaces it. The rest belongs to the user - their
settings and profiles, their conversations and task history, their API keys - and no
update may overwrite or remove it.

The rules here:

* a path under a user-data folder is user data, whatever its name;
* an update that would replace or write over a user-data file is refused, not merged
  and not "backed up and replaced" - the payload has no business carrying those files;
* before an update copies anything, every user-data file is copied into
  ``old/<version>/user-data/`` inside the install, so a rollback keeps them even if
  something else goes wrong;
* nothing is deleted. A safety copy is a copy, not a move.
"""
from __future__ import annotations

import shutil
from pathlib import Path

#: Folders inside an install that hold the user's own files.
USER_DATA_FOLDERS = (
    "app/config",   # settings and profiles
    "app/memory",   # conversations and task history
    "app/keys",     # API keys and signing keys
)


class UserDataError(RuntimeError):
    """An update tried to write over something that belongs to the user."""


def _posix(path: str) -> str:
    return str(path).replace("\\", "/").strip("/")


def is_user_data(relative: str) -> bool:
    """True when this install-relative path is one of the user's own files."""
    path = _posix(relative)
    return any(path == folder or path.startswith(folder + "/") for folder in USER_DATA_FOLDERS)


def files(target) -> list[str]:
    """Every user-data file that exists in an install, sorted, install-relative."""
    target = Path(target)
    found = []
    for folder in USER_DATA_FOLDERS:
        root = target / folder
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if path.is_file() and not path.is_symlink():
                found.append(path.relative_to(target).as_posix())
    return found


def assert_untouched(paths) -> None:
    """Refuse an update whose payload would write over the user's own files."""
    offenders = sorted({_posix(path) for path in paths if is_user_data(path)})
    if offenders:
        listed = ", ".join(offenders[:5])
        more = "" if len(offenders) <= 5 else f" and {len(offenders) - 5} more"
        raise UserDataError(
            f"the payload carries user files: {listed}{more}. An update does not write "
            "over settings, memory or keys - take them out of the payload."
        )


def safety_copy(target, destination) -> list[str]:
    """Copy every user-data file into ``destination`` before an update runs."""
    target = Path(target)
    destination = Path(destination)
    copied = []
    for relative in files(target):
        source = target / relative
        # The copy keeps the same layout under the destination, without the leading
        # user-data folder twice: old/<version>/user-data/app/config/...
        place = destination / relative
        place.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, place)
        copied.append(relative)
    return copied
