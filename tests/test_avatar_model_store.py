import json
import struct
import tempfile
import unittest
from pathlib import Path

from core.avatar_model_store import AvatarModelStore


def make_vrm(*, extension=True, skins=True, external_uri=None, magic=b"glTF", version=2):
    document = {
        "asset": {"version": "2.0"},
        "extensionsUsed": ["VRMC_vrm"] if extension else [],
        "extensions": {"VRMC_vrm": {}} if extension else {},
        "nodes": [{}],
        "meshes": [{}],
        "skins": [{}] if skins else [],
        "buffers": [{"byteLength": 4}],
    }
    if external_uri:
        document["images"] = [{"uri": external_uri}]
    payload = json.dumps(document, separators=(",", ":")).encode("utf-8")
    payload += b" " * ((4 - len(payload) % 4) % 4)
    binary = b"\x00\x00\x00\x00"
    chunks = (
        struct.pack("<II", len(payload), 0x4E4F534A) + payload
        + struct.pack("<II", len(binary), 0x004E4942) + binary
    )
    total = 12 + len(chunks)
    return magic + struct.pack("<II", version, total) + chunks


class AvatarModelStoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "models"
        self.store = AvatarModelStore(self.root)

    def test_save_load_and_metadata_are_isolated_per_assistant(self):
        jarvis = make_vrm()
        edith = make_vrm()
        first = self.store.save("jarvis", jarvis)
        second = self.store.save("edith", edith)
        self.assertEqual(first["profile_id"], "jarvis")
        self.assertEqual(second["profile_id"], "edith")
        self.assertEqual(self.store.load("jarvis"), jarvis)
        self.assertEqual(self.store.load("edith"), edith)
        self.assertTrue(self.store.has_model("jarvis"))
        self.assertEqual(self.store.metadata("jarvis")["vrm_extension"], "VRMC_vrm")

    def test_reject_invalid_glb_header_version_and_length(self):
        valid = make_vrm()
        with self.assertRaises(ValueError):
            self.store.save("jarvis", b"NOPE" + valid[4:])
        with self.assertRaises(ValueError):
            self.store.save("jarvis", make_vrm(version=1))
        with self.assertRaises(ValueError):
            self.store.save("jarvis", valid[:-1])

    def test_reject_missing_vrm_extension_or_humanoid_skin(self):
        with self.assertRaises(ValueError):
            self.store.save("jarvis", make_vrm(extension=False))
        with self.assertRaises(ValueError):
            self.store.save("jarvis", make_vrm(skins=False))

    def test_reject_external_asset_urls(self):
        with self.assertRaises(ValueError):
            self.store.save("jarvis", make_vrm(external_uri="https://example.invalid/body.png"))

    def test_reject_unknown_or_malformed_profile_ids(self):
        with self.assertRaises(ValueError):
            self.store.save("../outside", make_vrm())
        with self.assertRaises(ValueError):
            self.store.save("not-a-profile", make_vrm())

    def test_delete_only_selected_assistant_model(self):
        self.store.save("jarvis", make_vrm())
        self.store.save("edith", make_vrm())
        self.assertTrue(self.store.delete("jarvis"))
        self.assertFalse(self.store.has_model("jarvis"))
        self.assertTrue(self.store.has_model("edith"))
        self.assertFalse(self.store.delete("jarvis"))


if __name__ == "__main__":
    unittest.main()
