"""P076 safe accessory catalog tests."""
import json
import struct
import tempfile
import unittest
from pathlib import Path

from core.avatar_asset_catalog import AvatarAssetCatalog


def make_glb(*, uri=None, meshes=True):
    doc = {"asset": {"version": "2.0"}, "meshes": [{}] if meshes else [], "buffers": []}
    if uri:
        doc["images"] = [{"uri": uri}]
    raw = json.dumps(doc, separators=(",", ":")).encode()
    raw += b" " * ((4 - len(raw) % 4) % 4)
    chunk = struct.pack("<II", len(raw), 0x4E4F534A) + raw
    return b"glTF" + struct.pack("<II", 2, 12 + len(chunk)) + chunk


class AvatarAssetCatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.catalog = AvatarAssetCatalog(self.root, {"jarvis", "edith"})

    def install(self, profile="jarvis", asset="hair_01", data=None, **kwargs):
        return self.catalog.install(
            profile, asset, "hair", data or make_glb(),
            license_name="CC-BY-4.0", attribution="Creator Name",
            **kwargs
        )

    def test_install_records_provenance_hash_and_profile_ownership(self):
        record = self.install()
        self.assertEqual(record["profile_id"], "jarvis")
        self.assertEqual(record["license"], "CC-BY-4.0")
        self.assertEqual(len(record["sha256"]), 64)
        self.assertEqual(record["attachment_status"], "catalogued_not_attached")
        self.assertEqual(len(self.catalog.list_assets("jarvis", "hair")), 1)
        self.assertEqual(self.catalog.list_assets("edith"), [])

    def test_requires_explicit_license_and_valid_category(self):
        with self.assertRaises(ValueError):
            self.catalog.install("jarvis", "hair_02", "hair", make_glb(), license_name="")
        with self.assertRaises(ValueError):
            self.catalog.install("jarvis", "hat_01", "hat", make_glb(), license_name="MIT")

    def test_rejects_remote_resources_and_invalid_glb(self):
        with self.assertRaises(ValueError):
            self.install(data=make_glb(uri="https://example.invalid/texture.png"))
        with self.assertRaises(ValueError):
            self.install(data=b"not a glb")

    def test_rejects_invalid_https_provenance_and_model_hash(self):
        with self.assertRaises(ValueError):
            self.install(source_url="http://example.com")
        with self.assertRaises(ValueError):
            self.install(compatible_model_sha256="not-a-hash")

    def test_detects_asset_tampering(self):
        self.install()
        (self.root / "jarvis" / "hair_01.glb").write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            self.catalog.list_assets("jarvis")

    def test_removal_is_profile_scoped(self):
        self.install()
        self.install(profile="edith")
        self.assertTrue(self.catalog.remove("jarvis", "hair_01"))
        self.assertEqual(self.catalog.list_assets("jarvis"), [])
        self.assertEqual(len(self.catalog.list_assets("edith")), 1)

    def test_rejects_path_traversal_and_unknown_profile(self):
        with self.assertRaises(ValueError):
            self.install(profile="../outside")
        with self.assertRaises(ValueError):
            self.install(asset="../outside")


if __name__ == "__main__":
    unittest.main()
