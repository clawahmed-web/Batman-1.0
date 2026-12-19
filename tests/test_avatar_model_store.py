import json
import struct
import tempfile
import unittest
from pathlib import Path

from core.avatar_model_store import AvatarModelStore, MAX_HUD_SELECTION_BYTES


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



    def test_hud_selection_persists_and_isolated_per_profile(self):
        self.store.save("jarvis", make_vrm())
        self.store.save("edith", make_vrm())
        self.store.set_hud_enabled("jarvis", True)
        reopened = AvatarModelStore(self.root)
        self.assertTrue(reopened.hud_enabled("jarvis"))
        self.assertFalse(reopened.hud_enabled("edith"))
        reopened.set_hud_enabled("jarvis", False)
        self.assertFalse(self.store.hud_enabled("jarvis"))

    def test_hud_selection_requires_model_and_valid_boolean(self):
        with self.assertRaises(ValueError):
            self.store.set_hud_enabled("jarvis", True)
        self.store.save("jarvis", make_vrm())
        with self.assertRaises(ValueError):
            self.store.set_hud_enabled("jarvis", 1)
        with self.assertRaises(ValueError):
            self.store.set_hud_enabled("../outside", True)

    def test_deleting_model_clears_hud_selection(self):
        self.store.save("jarvis", make_vrm())
        self.store.set_hud_enabled("jarvis", True)
        self.assertTrue(self.store.delete("jarvis"))
        self.assertFalse(self.store.hud_enabled("jarvis"))

    def test_corrupt_hud_selection_fails_closed(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.store.hud_selection_path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.hud_enabled("jarvis")


    def test_oversized_hud_selection_fails_closed(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.store.hud_selection_path.write_text(
            " " * (MAX_HUD_SELECTION_BYTES + 1), encoding="utf-8"
        )
        with self.assertRaises(ValueError):
            self.store.hud_enabled("jarvis")

    def test_hud_selection_symlink_fails_closed(self):
        self.root.mkdir(parents=True, exist_ok=True)
        target = self.root / "outside.json"
        target.write_text("{}", encoding="utf-8")
        try:
            self.store.hud_selection_path.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this runner")
        with self.assertRaises(ValueError):
            self.store.hud_enabled("jarvis")

if __name__ == "__main__":
    unittest.main()
