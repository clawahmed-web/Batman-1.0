"""P208.54: type-aware exports are explicit, verified and non-destructive."""
import hashlib
import json
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

from core.avatar_model_store import AvatarModelStore
from core.profile_asset_export import (
    ProfileAssetExportError,
    export_avatar_model,
    export_saved_persona,
)


@dataclass(frozen=True)
class Persona:
    id: str
    name: str
    instructions: str
    description: str = ""
    source_preset_id: str = ""


def valid_vrm() -> bytes:
    import struct
    document = {
        "asset": {"version": "2.0"},
        "nodes": [{}],
        "meshes": [{}],
        "skins": [{}],
        "extensionsUsed": ["VRMC_vrm"],
        "extensions": {"VRMC_vrm": {}},
    }
    chunk = json.dumps(document, separators=(",", ":")).encode("utf-8")
    chunk += b" " * ((4 - len(chunk) % 4) % 4)
    total = 12 + 8 + len(chunk)
    return b"glTF" + struct.pack("<II", 2, total) + struct.pack("<II", len(chunk), 0x4E4F534A) + chunk


class ProfileAssetExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.managed = self.root / "config"
        self.managed.mkdir()
        self.destination = self.root / "exports"
        self.destination.mkdir()
        self.persona = Persona("analyst", "Research Analyst", "Be precise and cite evidence.", "Custom", "analyst-preset")

    def test_exports_exact_saved_persona_with_versioned_schema_and_hash(self):
        target = self.destination / "analyst.json"
        result = export_saved_persona(
            "analyst", target, persona_getter=lambda key: self.persona,
            managed_root=self.managed,
        )
        payload = target.read_bytes()
        document = json.loads(payload)
        self.assertEqual(document["format"], "batman.saved-persona.v1")
        self.assertEqual(document["persona"], {
            "id": "analyst", "name": "Research Analyst",
            "instructions": "Be precise and cite evidence.",
            "description": "Custom", "source_preset_id": "analyst-preset",
        })
        self.assertEqual(result.sha256, hashlib.sha256(payload).hexdigest())
        self.assertEqual(result.bytes_written, len(payload))
        self.assertEqual(result.asset_type, "persona")

    def test_persona_export_does_not_export_profile_registry_or_credentials(self):
        target = self.destination / "persona.json"
        export_saved_persona(
            "analyst", target, persona_getter=lambda key: self.persona,
            managed_root=self.managed,
        )
        document = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(set(document), {"format", "persona"})
        self.assertEqual(set(document["persona"]), {
            "id", "name", "instructions", "description", "source_preset_id"
        })

    def test_invalid_persona_identifier_is_rejected_before_reading_store(self):
        called = []
        with self.assertRaises(ValueError):
            export_saved_persona(
                "../analyst", self.destination / "bad.json",
                persona_getter=lambda key: called.append(key),
                managed_root=self.managed,
            )
        self.assertEqual(called, [])
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_invalid_source_preset_identifier_is_refused(self):
        malformed = Persona("analyst", "Research Analyst", "Be precise.", source_preset_id="../preset")
        with self.assertRaises(ProfileAssetExportError):
            export_saved_persona(
                "analyst", self.destination / "bad-source.json",
                persona_getter=lambda key: malformed, managed_root=self.managed,
            )
        self.assertFalse((self.destination / "bad-source.json").exists())

    def test_unknown_persona_is_refused_without_creating_output(self):
        target = self.destination / "missing.json"
        with self.assertRaises(ProfileAssetExportError):
            export_saved_persona(
                "missing", target, persona_getter=lambda key: (_ for _ in ()).throw(KeyError(key)),
                managed_root=self.managed,
            )
        self.assertFalse(target.exists())
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_persona_identity_or_schema_mismatch_is_refused(self):
        target = self.destination / "wrong.json"
        wrong = Persona("other", "Other", "instructions")
        with self.assertRaises(ProfileAssetExportError):
            export_saved_persona(
                "analyst", target, persona_getter=lambda key: wrong,
                managed_root=self.managed,
            )
        self.assertFalse(target.exists())

    def test_existing_persona_export_destination_is_never_overwritten(self):
        target = self.destination / "keep.json"
        target.write_bytes(b"keep this")
        with self.assertRaises(ProfileAssetExportError):
            export_saved_persona(
                "analyst", target, persona_getter=lambda key: self.persona,
                managed_root=self.managed,
            )
        self.assertEqual(target.read_bytes(), b"keep this")

    def test_export_rejects_relative_parent_traversal_and_wrong_suffix(self):
        for target in ("relative.json", self.destination / ".." / "escape.json",
                       self.destination / "persona.txt"):
            with self.subTest(target=target):
                with self.assertRaises(ValueError):
                    export_saved_persona(
                        "analyst", target, persona_getter=lambda key: self.persona,
                        managed_root=self.managed,
                    )
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_export_rejects_destination_inside_managed_config_root(self):
        with self.assertRaises(ProfileAssetExportError):
            export_saved_persona(
                "analyst", self.managed / "copy.json",
                persona_getter=lambda key: self.persona, managed_root=self.managed,
            )
        self.assertEqual(list(self.managed.iterdir()), [])

    def test_export_rejects_symlinked_destination_parent(self):
        linked = self.root / "linked"
        try:
            linked.symlink_to(self.destination, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable")
        with self.assertRaises(ProfileAssetExportError):
            export_saved_persona(
                "analyst", linked / "persona.json",
                persona_getter=lambda key: self.persona, managed_root=self.managed,
            )
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_avatar_export_validates_model_and_owner_metadata(self):
        store = AvatarModelStore(root=self.managed / "avatars" / "models",
                                 allowed_profiles={"jarvis"})
        original = valid_vrm()
        store.save("jarvis", original)
        target = self.destination / "jarvis.vrm"
        result = export_avatar_model("jarvis", target, avatar_store=store)
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(result.sha256, hashlib.sha256(original).hexdigest())
        self.assertEqual(result.asset_type, "avatar_model")
        self.assertEqual(store.load("jarvis"), original)

    def test_avatar_export_refuses_missing_model_and_keeps_destination_empty(self):
        store = AvatarModelStore(root=self.managed / "avatars" / "models",
                                 allowed_profiles={"jarvis"})
        with self.assertRaises(ProfileAssetExportError):
            export_avatar_model("jarvis", self.destination / "missing.vrm", avatar_store=store)
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_avatar_export_refuses_invalid_vrm_payload(self):
        store = AvatarModelStore(root=self.managed / "avatars" / "models",
                                 allowed_profiles={"jarvis"})
        profile_dir = store.profile_dir("jarvis")
        profile_dir.mkdir(parents=True)
        model = profile_dir / "avatar.vrm"
        model.write_bytes(b"not-a-vrm")
        metadata = {"profile_id": "jarvis", "sha256": hashlib.sha256(b"not-a-vrm").hexdigest(),
                    "size_bytes": len(b"not-a-vrm")}
        store.metadata_path_for("jarvis").write_text(json.dumps(metadata), encoding="utf-8")
        with self.assertRaises(ProfileAssetExportError):
            export_avatar_model("jarvis", self.destination / "invalid.vrm", avatar_store=store)
        self.assertFalse((self.destination / "invalid.vrm").exists())
        self.assertEqual(model.read_bytes(), b"not-a-vrm")

    def test_avatar_export_refuses_metadata_owned_by_another_assistant(self):
        store = AvatarModelStore(root=self.managed / "avatars" / "models",
                                 allowed_profiles={"jarvis"})
        store.save("jarvis", valid_vrm())
        metadata_path = store.metadata_path_for("jarvis")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["profile_id"] = "edith"
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
        with self.assertRaises(ProfileAssetExportError):
            export_avatar_model("jarvis", self.destination / "foreign.vrm", avatar_store=store)
        self.assertFalse((self.destination / "foreign.vrm").exists())

    def test_avatar_export_refuses_tampered_integrity_metadata(self):
        store = AvatarModelStore(root=self.managed / "avatars" / "models",
                                 allowed_profiles={"jarvis"})
        store.save("jarvis", valid_vrm())
        metadata_path = store.metadata_path_for("jarvis")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["sha256"] = "0" * 64
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
        with self.assertRaises(ProfileAssetExportError):
            export_avatar_model("jarvis", self.destination / "tampered.vrm", avatar_store=store)
        self.assertFalse((self.destination / "tampered.vrm").exists())

    def test_avatar_export_rejects_symlinked_model_or_metadata(self):
        store = AvatarModelStore(root=self.managed / "avatars" / "models",
                                 allowed_profiles={"jarvis"})
        store.save("jarvis", valid_vrm())
        model = store.path_for("jarvis")
        outside = self.root / "outside.vrm"
        outside.write_bytes(model.read_bytes())
        model.unlink()
        try:
            model.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable")
        with self.assertRaises(ProfileAssetExportError):
            export_avatar_model("jarvis", self.destination / "linked.vrm", avatar_store=store)
        self.assertTrue(outside.exists())
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_avatar_export_never_overwrites_existing_destination(self):
        store = AvatarModelStore(root=self.managed / "avatars" / "models",
                                 allowed_profiles={"jarvis"})
        store.save("jarvis", valid_vrm())
        target = self.destination / "keep.vrm"
        target.write_bytes(b"keep")
        with self.assertRaises(ProfileAssetExportError):
            export_avatar_model("jarvis", target, avatar_store=store)
        self.assertEqual(target.read_bytes(), b"keep")
        self.assertIsNotNone(store.load("jarvis"))

    def test_ui_exposes_only_domain_scoped_export_actions(self):
        ui = (Path(__file__).resolve().parents[1] / "app" / "gui" /
              "profile_asset_review_dialog.py").read_text(encoding="utf-8")
        self.assertIn("EXPORT ONE SAVED PERSONA", ui)
        self.assertIn("EXPORT ONE ASSISTANT AVATAR MODEL", ui)
        self.assertIn("export_saved_persona(persona.id, filename)", ui)
        self.assertIn("export_avatar_model(profile.id, filename", ui)
        self.assertIn("list_saved_personas()", ui)
        self.assertIn("store.has_model(profile.id)", ui)
        self.assertIn("QFileDialog.getOpenFileName", ui)
        self.assertIn("import_saved_persona_export(filename)", ui)
        self.assertIn("Confirm Persona restore", ui)
        self.assertIn("QMessageBox.StandardButton.No", ui)
        self.assertNotIn(".unlink(", ui)
        self.assertNotIn("shutil.rmtree", ui)

    def test_avatar_export_destination_is_outside_entire_managed_config_root(self):
        store = AvatarModelStore(root=self.managed / "avatars" / "models",
                                 allowed_profiles={"jarvis"})
        store.save("jarvis", valid_vrm())
        with self.assertRaises(ProfileAssetExportError):
            export_avatar_model(
                "jarvis", self.managed / "local-copy.vrm", avatar_store=store,
                managed_root=self.managed,
            )
        self.assertTrue(store.path_for("jarvis").is_file())
        self.assertFalse((self.managed / "local-copy.vrm").exists())

    def test_failed_export_leaves_no_staging_files(self):
        target = self.destination / "safe.json"
        with self.assertRaises(ProfileAssetExportError):
            export_saved_persona(
                "missing", target, persona_getter=lambda key: (_ for _ in ()).throw(KeyError(key)),
                managed_root=self.managed,
            )
        self.assertEqual(list(self.destination.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
