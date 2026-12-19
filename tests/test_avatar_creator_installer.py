import hashlib
import io
import json
import shutil
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from core.avatar_creator_installer import (
    AvatarCreatorInstallError,
    AvatarCreatorInstaller,
    PACK_FILENAME,
)


class FakeResponse(io.BytesIO):
    def __init__(self, payload):
        super().__init__(payload)
        self.headers = {"Content-Length": str(len(payload))}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class AvatarCreatorInstallerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "avatar_creator"
        self.base_url = "https://example.invalid/releases/download/test"
        self.pack = self._make_pack()
        self.digest = hashlib.sha256(self.pack).hexdigest()
        self.checksum = f"{self.digest}  {PACK_FILENAME}\n".encode("ascii")

    @staticmethod
    def _make_pack(extra=None):
        buffer = io.BytesIO()
        files = {
            "LICENSE": "MIT License\n",
            "ASSETS.md": "All avatar assets are CC0.\n",
            "web/editor/index.html": "<html>avatar editor</html>",
            "web/assets/index.json": "{}",
            "web/vendor/three.min.js": "// local three",
            "web/lib/avatar-core.js": "// local core",
        }
        if extra:
            files.update(extra)
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        return buffer.getvalue()

    def _installer(self, *, checksum=None, pack=None, expected=None):
        checksum = self.checksum if checksum is None else checksum
        pack = self.pack if pack is None else pack
        responses = {
            self.base_url + "/SHA256SUMS": checksum,
            self.base_url + "/" + PACK_FILENAME: pack,
        }

        def opener(request, timeout):
            url = request.full_url
            if url not in responses:
                raise AssertionError(f"Unexpected download URL: {url}")
            return FakeResponse(responses[url])

        return AvatarCreatorInstaller(
            self.root,
            opener=opener,
            release_base_url=self.base_url,
            expected_sha256=expected or self.digest,
        )

    def test_install_verifies_checksum_and_required_local_editor_files(self):
        installer = self._installer()
        self.assertFalse(installer.is_installed())
        installed = installer.install()
        self.assertEqual(installed, self.root)
        self.assertTrue(installer.is_installed())
        self.assertEqual(installer.editor_entrypoint(), self.root / "web/editor/index.html")
        marker = json.loads((self.root / "install.json").read_text(encoding="utf-8"))
        self.assertEqual(marker["archive_sha256"], self.digest)
        self.assertTrue((self.root / "ASSETS.md").is_file())

    def test_checksum_mismatch_does_not_create_install(self):
        installer = self._installer(expected="0" * 64)
        with self.assertRaises(AvatarCreatorInstallError):
            installer.install()
        self.assertFalse(self.root.exists())

    def test_failed_reinstall_preserves_previous_good_pack(self):
        installer = self._installer()
        installer.install()
        marker_before = (self.root / "install.json").read_bytes()
        bad = self._installer(expected="0" * 64)
        with self.assertRaises(AvatarCreatorInstallError):
            bad.install()
        self.assertEqual((self.root / "install.json").read_bytes(), marker_before)
        self.assertTrue(installer.is_installed())

    def test_zip_path_traversal_is_rejected(self):
        payload = self._make_pack({"../escaped.txt": "no"})
        digest = hashlib.sha256(payload).hexdigest()
        installer = self._installer(
            checksum=f"{digest}  {PACK_FILENAME}\n".encode("ascii"),
            pack=payload,
            expected=digest,
        )
        with self.assertRaises(AvatarCreatorInstallError):
            installer.install()
        self.assertFalse((self.root.parent / "escaped.txt").exists())

    def test_zip_symlink_is_rejected(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, content in {
                "LICENSE": "MIT License",
                "ASSETS.md": "CC0",
                "web/editor/index.html": "editor",
                "web/assets/index.json": "{}",
                "web/vendor/three.js": "three",
                "web/lib/core.js": "core",
            }.items():
                archive.writestr(name, content)
            link = zipfile.ZipInfo("web/vendor/link")
            link.create_system = 3
            link.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(link, "target")
        payload = buffer.getvalue()
        digest = hashlib.sha256(payload).hexdigest()
        installer = self._installer(
            checksum=f"{digest}  {PACK_FILENAME}\n".encode("ascii"),
            pack=payload,
            expected=digest,
        )
        with self.assertRaises(AvatarCreatorInstallError):
            installer.install()

    def test_remove_is_scoped_to_the_managed_pack(self):
        installer = self._installer()
        installer.install()
        sibling = self.root.parent / "user-config.json"
        sibling.write_text("keep", encoding="utf-8")
        self.assertTrue(installer.remove())
        self.assertFalse(self.root.exists())
        self.assertEqual(sibling.read_text(encoding="utf-8"), "keep")
        self.assertFalse(installer.remove())


if __name__ == "__main__":
    unittest.main()
