"""Optional, checksum-verified installer for the local full-body avatar creator pack.

The installer runs only when explicitly invoked. It never records or uploads avatar data.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


PACK_VERSION = "avatar-creator-pack-v1"
UPSTREAM_SHA = "1435345c66da752e0e7a3b6cbae2c09bb1766c98"
PACK_SHA256 = "05c2ddf57566fb59ccdc72e8d8820615e477857e0a7a4b550414b42232d85f83"
RELEASE_BASE_URL = (
    "https://github.com/clawahmed-web/Batman-1.0/releases/download/"
    + PACK_VERSION
)
PACK_FILENAME = "avatar-creator-pack.zip"
MAX_DOWNLOAD_BYTES = 200 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 300 * 1024 * 1024
MAX_FILES = 8000
MAX_CHECKSUM_BYTES = 4096

# A packaged BATMAN build ships the pinned pack inside its own folder, so the
# avatar studio opens with no download and no separate install step. A source
# checkout has no such folder and keeps the explicit download path.
BUNDLED_RELATIVE = ("vendor", "avatar_creator")


def bundled_root() -> Path:
    """Where a packaged build keeps its bundled copy of the pinned pack."""
    from core import paths
    return paths.app_dir().joinpath(*BUNDLED_RELATIVE)


class AvatarCreatorInstallError(RuntimeError):
    """Raised when the optional avatar creator pack cannot be safely installed."""


class AvatarCreatorInstaller:
    """Download and atomically install the pinned static avatar creator pack."""

    def __init__(
        self,
        root=None,
        *,
        opener=None,
        release_base_url: str = RELEASE_BASE_URL,
        expected_sha256: str = PACK_SHA256,
        progress=None,
        bundled_dir=None,
    ):
        if root is None:
            from core.paths import config_dir
            root = config_dir() / "avatar_creator"
        self.install_dir = Path(os.path.abspath(Path(root).expanduser()))
        self.bundled_dir = (
            bundled_root() if bundled_dir is None
            else Path(os.path.abspath(Path(bundled_dir).expanduser()))
        )
        self.release_base_url = release_base_url.rstrip("/")
        self.expected_sha256 = str(expected_sha256).lower()
        self._opener = opener or urllib.request.urlopen
        self.progress = progress
        if len(self.expected_sha256) != 64 or any(
            char not in "0123456789abcdef" for char in self.expected_sha256
        ):
            raise ValueError("Invalid pinned avatar pack SHA-256")

    @property
    def pack_url(self) -> str:
        return f"{self.release_base_url}/{PACK_FILENAME}"

    @property
    def checksum_url(self) -> str:
        return f"{self.release_base_url}/SHA256SUMS"

    def _open(self, url: str, timeout: int):
        request = urllib.request.Request(
            url, headers={"User-Agent": "BATMAN-1.0 avatar-pack installer"}
        )
        return self._opener(request, timeout=timeout)

    def _read_pinned_checksum(self) -> str:
        try:
            with self._open(self.checksum_url, 30) as response:
                raw = response.read(MAX_CHECKSUM_BYTES + 1)
        except Exception as exc:
            raise AvatarCreatorInstallError(
                "Could not retrieve the avatar pack checksum from the BATMAN release."
            ) from exc
        if len(raw) > MAX_CHECKSUM_BYTES:
            raise AvatarCreatorInstallError("Avatar pack checksum file is too large.")
        try:
            text = raw.decode("ascii")
        except UnicodeDecodeError as exc:
            raise AvatarCreatorInstallError("Avatar pack checksum is not valid ASCII.") from exc
        for line in text.splitlines():
            fields = line.strip().split()
            if len(fields) == 2 and fields[1].lstrip("*") == PACK_FILENAME:
                digest = fields[0].lower()
                if digest != self.expected_sha256:
                    raise AvatarCreatorInstallError(
                        "The published avatar pack checksum does not match the pinned BATMAN build."
                    )
                return digest
        raise AvatarCreatorInstallError("The release checksum does not list the avatar pack.")

    def _download(self, destination: Path) -> None:
        try:
            with self._open(self.pack_url, 90) as response:
                declared = response.headers.get("Content-Length")
                total = int(declared) if declared else None
                if total is not None and (total < 1 or total > MAX_DOWNLOAD_BYTES):
                    raise AvatarCreatorInstallError("Avatar pack download size is outside the allowed limit.")
                downloaded = 0
                with destination.open("wb") as stream:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        downloaded += len(chunk)
                        if downloaded > MAX_DOWNLOAD_BYTES:
                            raise AvatarCreatorInstallError("Avatar pack exceeds the download size limit.")
                        stream.write(chunk)
                        if self.progress:
                            self.progress(downloaded, total)
        except AvatarCreatorInstallError:
            raise
        except Exception as exc:
            raise AvatarCreatorInstallError("Could not download the avatar creator pack.") from exc

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _safe_extract(archive_path: Path, stage: Path) -> None:
        try:
            with zipfile.ZipFile(archive_path, "r") as archive:
                infos = archive.infolist()
                if len(infos) > MAX_FILES:
                    raise AvatarCreatorInstallError("Avatar pack contains too many files.")
                total_size = sum(info.file_size for info in infos if not info.is_dir())
                if total_size > MAX_UNCOMPRESSED_BYTES:
                    raise AvatarCreatorInstallError("Avatar pack expands beyond the allowed size.")
                bad_entry = archive.testzip()
                if bad_entry is not None:
                    raise AvatarCreatorInstallError(f"Avatar pack CRC check failed: {bad_entry}")
                stage_root = stage.resolve()
                for info in infos:
                    name = info.filename
                    if not name or "\\" in name or "\x00" in name or ":" in name or name.startswith("/"):
                        raise AvatarCreatorInstallError("Avatar pack contains an unsafe path.")
                    relative = PurePosixPath(name)
                    if relative.is_absolute() or any(part in ("", ".", "..") for part in relative.parts):
                        raise AvatarCreatorInstallError("Avatar pack contains a path traversal entry.")
                    if relative.parts and ":" in relative.parts[0]:
                        raise AvatarCreatorInstallError("Avatar pack contains a drive-qualified path.")
                    mode = (info.external_attr >> 16) & 0o170000
                    if mode == stat.S_IFLNK:
                        raise AvatarCreatorInstallError("Avatar pack symlinks are not allowed.")
                    target = stage.joinpath(*relative.parts)
                    if not target.resolve().is_relative_to(stage_root):
                        raise AvatarCreatorInstallError("Avatar pack entry escapes the install directory.")
                    if info.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(info, "r") as source, target.open("xb") as output:
                        shutil.copyfileobj(source, output)
        except AvatarCreatorInstallError:
            raise
        except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
            raise AvatarCreatorInstallError("Avatar pack archive is invalid or could not be extracted.") from exc

    @staticmethod
    def _validate_pack(stage: Path) -> None:
        required = (
            stage / "LICENSE",
            stage / "ASSETS.md",
            stage / "web" / "editor" / "index.html",
            stage / "web" / "assets" / "index.json",
        )
        if any(not path.is_file() for path in required):
            raise AvatarCreatorInstallError("Avatar pack is missing required editor or license files.")
        if not (stage / "web" / "vendor").is_dir() or not (stage / "web" / "lib").is_dir():
            raise AvatarCreatorInstallError("Avatar pack is missing its local browser dependencies.")
        if "MIT License" not in (stage / "LICENSE").read_text(encoding="utf-8", errors="replace"):
            raise AvatarCreatorInstallError("Avatar editor MIT license notice is missing.")
        if "CC0" not in (stage / "ASSETS.md").read_text(encoding="utf-8", errors="replace"):
            raise AvatarCreatorInstallError("Avatar asset CC0 license notice is missing.")

    def _replace_install(self, stage: Path) -> None:
        self.install_dir.parent.mkdir(parents=True, exist_ok=True)
        backup = self.install_dir.with_name(self.install_dir.name + ".backup")
        if backup.is_symlink() or backup.is_file():
            backup.unlink()
        elif backup.exists():
            shutil.rmtree(backup)
        had_install = self.install_dir.exists() or self.install_dir.is_symlink()
        if had_install:
            os.replace(self.install_dir, backup)
        try:
            os.replace(stage, self.install_dir)
        except Exception:
            if had_install and backup.exists() and not self.install_dir.exists():
                os.replace(backup, self.install_dir)
            raise
        if backup.is_dir():
            shutil.rmtree(backup)
        elif backup.exists() or backup.is_symlink():
            backup.unlink()

    def install(self) -> Path:
        """Install the pinned pack. This is an explicit, user-triggered network action."""
        self.install_dir.parent.mkdir(parents=True, exist_ok=True)
        expected = self._read_pinned_checksum()
        with tempfile.TemporaryDirectory(
            prefix=".batman-avatar-pack-", dir=self.install_dir.parent
        ) as temporary:
            temporary_dir = Path(temporary)
            archive_path = temporary_dir / PACK_FILENAME
            self._download(archive_path)
            actual = self._sha256(archive_path)
            if actual != expected:
                raise AvatarCreatorInstallError("Avatar pack SHA-256 verification failed.")
            stage = temporary_dir / "stage"
            stage.mkdir()
            self._safe_extract(archive_path, stage)
            self._validate_pack(stage)
            marker = {
                "pack_version": PACK_VERSION,
                "upstream_sha": UPSTREAM_SHA,
                "archive_sha256": actual,
                "installed_at": datetime.now(timezone.utc).isoformat(),
            }
            (stage / "install.json").write_text(
                json.dumps(marker, sort_keys=True), encoding="utf-8"
            )
            self._replace_install(stage)
        return self.install_dir

    def _verified(self, root: Path) -> bool:
        """True when this directory holds the pinned pack with a matching marker."""
        if root.is_symlink():
            return False
        marker_path = root / "install.json"
        try:
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        if not isinstance(marker, dict):
            return False
        return (
            marker.get("pack_version") == PACK_VERSION
            and marker.get("upstream_sha") == UPSTREAM_SHA
            and marker.get("archive_sha256") == self.expected_sha256
            and (root / "web" / "editor" / "index.html").is_file()
            and (root / "web" / "assets" / "index.json").is_file()
        )

    def installed_copy(self) -> bool:
        """True when a separately installed copy exists (wins over the bundled one)."""
        return self._verified(self.install_dir)

    def bundled_available(self) -> bool:
        """True when this build carries the pack inside itself."""
        return self._verified(self.bundled_dir)

    def is_installed(self) -> bool:
        return self.installed_copy() or self.bundled_available()

    def active_root(self) -> Path | None:
        if self.installed_copy():
            return self.install_dir
        if self.bundled_available():
            return self.bundled_dir
        return None

    def editor_entrypoint(self) -> Path | None:
        root = self.active_root()
        if root is None:
            return None
        return root / "web" / "editor" / "index.html"

    def remove(self) -> bool:
        """Remove only this managed pack directory, leaving other BATMAN data intact."""
        if not self.install_dir.exists() and not self.install_dir.is_symlink():
            return False
        if self.install_dir.is_symlink() or self.install_dir.is_file():
            self.install_dir.unlink()
        else:
            shutil.rmtree(self.install_dir)
        return True
