"""The private mode's own store: a separate folder, every record sealed, no key in the code.

The matrix asks for two things together, and they only work together: storage with its own
encryption boundary, and keys that come from the operating system's key store rather than from
anything written in the code. A separate folder that holds plaintext is a different drawer, not
a boundary; encryption with a key compiled into the program is not encryption.

So this store:

* lives in its own folder and refuses to be opened inside the normal one - a store you can
  reach from the ordinary app is not separate;
* will not open at all without a key source. There is no default key, no fallback constant and
  no "if no key, store it anyway": the answer when there is no key is a refusal;
* seals every record with AES-256-GCM, bound to the record's own name, so a file copied over
  another one does not open;
* names records with an opaque id and puts the title *inside* the sealed blob, so a directory
  listing says how many records there are and nothing about what they are;
* keeps what it removes: a delete moves the record into ``old/``, it does not unlink it;
* can be re-keyed, which re-seals every record under the new key and leaves nothing behind
  under the old one.

On Linux the files are 0600 and the folder 0700. Windows has no POSIX mode bits, so there the
protection is the user profile's own access control plus a key wrapped by DPAPI - the store
does not claim a permission bit it cannot set.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import time
from pathlib import Path

from core import adult_mode_crypto as crypto
from core import adult_mode_storage as storage

STORE_DIR = "private-store"
RECORD_SUFFIX = ".enc"
OLD_DIR = "old"
MAX_RECORD_BYTES = 2 * 1024 * 1024
_ID = re.compile(r"[0-9a-f]{16}")


class PrivateStoreError(RuntimeError):
    """The store cannot be opened or changed as asked."""


class PrivateStore:
    """One encrypted, separate store for the private mode."""

    def __init__(self, root, *, source=None, normal_root=None):
        if source is None:
            raise PrivateStoreError(
                "a private store needs a key from the system key store; a key written in the "
                "code is not a key")
        if not hasattr(source, "get"):
            raise PrivateStoreError("the key source has to be able to give a key")
        self.source = source
        self.root = self._separate(root, normal_root)
        self._prepare()

    # -- the boundary ------------------------------------------------------
    def _separate(self, root, normal_root) -> Path:
        candidate = Path(os.path.realpath(root))
        bases = [Path(os.path.realpath(normal_root))] if normal_root else []
        bases.append(Path(os.path.realpath(storage.root())))
        for base in bases:
            if candidate == base or base in candidate.parents:
                raise PrivateStoreError(
                    "the private store cannot live inside the normal storage; it is the "
                    "boundary, not a folder in it")
        if candidate == Path(candidate.anchor):
            raise PrivateStoreError("the private store cannot be the root of a drive")
        return candidate

    def _prepare(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.root, 0o700)
        except OSError:
            pass

    # -- records -----------------------------------------------------------
    def put(self, data: dict, *, record_id: str | None = None) -> str:
        """Seal one record. The title lives inside the blob, never in the file name."""
        if not isinstance(data, dict):
            raise PrivateStoreError("a record is a mapping of fields")
        for name in ("title", "body"):
            if name not in data:
                raise PrivateStoreError(f"a record says its {name}")
        identifier = record_id or secrets.token_hex(8)
        if not isinstance(identifier, str) or not _ID.fullmatch(identifier):
            raise PrivateStoreError("a record id is sixteen lower-case hex characters")
        payload = json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8")
        if len(payload) > MAX_RECORD_BYTES:
            raise PrivateStoreError("that record is larger than this store takes")
        sealed = crypto.seal(payload, source=self.source, aad=identifier.encode("utf-8"))
        target = self.path_of(identifier)
        temporary = target.with_name(target.name + ".part")
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(sealed)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
        return identifier

    def get(self, record_id: str) -> dict:
        target = self.path_of(record_id)
        if not target.is_file():
            raise PrivateStoreError("there is no such record")
        opened = crypto.open_sealed(target.read_bytes(), source=self.source,
                                    aad=str(record_id).encode("utf-8"))
        try:
            data = json.loads(opened.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PrivateStoreError("that record does not read back as one") from exc
        if not isinstance(data, dict):
            raise PrivateStoreError("that record does not read back as one")
        return data

    def path_of(self, record_id: str) -> Path:
        if not isinstance(record_id, str) or not _ID.fullmatch(record_id):
            raise PrivateStoreError("a record id is sixteen lower-case hex characters")
        return self.root / f"{record_id}{RECORD_SUFFIX}"

    def ids(self) -> tuple:
        """The records that exist, by opaque id. A listing says nothing about content."""
        return tuple(sorted(path.name[: -len(RECORD_SUFFIX)]
                            for path in self.root.glob(f"*{RECORD_SUFFIX}")))

    def titles(self) -> dict:
        """Id to title, which means opening every record, which means the key."""
        return {identifier: self.get(identifier).get("title", "") for identifier in self.ids()}

    def delete(self, record_id: str) -> Path:
        """Move a record into old/. Nothing in this store is unlinked."""
        target = self.path_of(record_id)
        if not target.is_file():
            raise PrivateStoreError("there is no such record")
        old = self.root / OLD_DIR
        old.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        destination = old / f"{record_id}.{stamp}{RECORD_SUFFIX}"
        os.replace(target, destination)
        return destination

    def rekey(self, new_source) -> int:
        """Re-seal every record under a new key, and leave nothing under the old one."""
        if new_source is None or not hasattr(new_source, "get"):
            raise PrivateStoreError("re-keying needs a key source")
        records = {identifier: self.get(identifier) for identifier in self.ids()}
        old_source = self.source
        self.source = new_source
        try:
            for identifier, data in records.items():
                self.put(data, record_id=identifier)
        except Exception:
            self.source = old_source
            raise
        return len(records)

    # -- checking it -------------------------------------------------------
    def verify(self) -> dict:
        """Open every record and report what does not hold."""
        problems = []
        opened = 0
        for path in sorted(self.root.iterdir()):
            if path.is_dir():
                continue
            if not path.name.endswith(RECORD_SUFFIX):
                problems.append({"file": path.name, "why": "not a sealed record"})
                continue
            identifier = path.name[: -len(RECORD_SUFFIX)]
            if not _ID.fullmatch(identifier):
                problems.append({"file": path.name, "why": "a name that is not an id"})
                continue
            try:
                self.get(identifier)
                opened += 1
            except crypto.CryptoError:
                problems.append({"file": path.name, "why": "does not open with this key"})
            except PrivateStoreError as exc:
                problems.append({"file": path.name, "why": str(exc)})
        return {"records": len(self.ids()), "opened": opened, "problems": problems}
