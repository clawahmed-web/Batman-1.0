"""P208.46: measure assistant profile, Persona and avatar stores as one root."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from core.profile_storage_roots import (
    build_profile_persona_avatar_roots,
    format_profile_storage_inventory,
)
from core.unified_storage_inventory import UnifiedStorageInventoryService


class ProfilePersonaAvatarStorageTests(unittest.TestCase):
    def test_registers_one_usage_only_config_root(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "config"
            roots = build_profile_persona_avatar_roots(config_root=config)
            self.assertEqual(len(roots), 1)
            self.assertEqual(roots[0].root_id, "assistant-config-library")
            self.assertEqual(roots[0].path, config.absolute())
            self.assertIsNone(roots[0].quota_bytes)
            self.assertEqual(roots[0].kind, "directory")

    def test_measures_profile_persona_vrm_and_avatar_assets_once(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "config"
            (config / "avatars" / "models" / "jarvis").mkdir(parents=True)
            (config / "avatars" / "accessories" / "jarvis").mkdir(parents=True)
            files = [
                config / "batman_profiles.json",
                config / "batman_persona_library.json",
                config / "avatars" / "jarvis.json",
                config / "avatars" / "models" / "jarvis" / "avatar.vrm",
                config / "avatars" / "accessories" / "jarvis" / "hair.glb",
            ]
            payloads = [b"profile", b"persona", b"appearance", b"vrm-model", b"accessory"]
            for path, payload in zip(files, payloads):
                path.write_bytes(payload)

            inventory = UnifiedStorageInventoryService(
                build_profile_persona_avatar_roots(config_root=config)
            ).scan()
            self.assertTrue(inventory.complete)
            self.assertEqual(inventory.total_measured_bytes, sum(map(len, payloads)))
            root = inventory.roots[0]
            self.assertEqual(root.status, "measured")
            self.assertEqual(root.entry_count, len(files))
            self.assertIsNone(root.remaining_bytes)
            self.assertEqual(
                sum(size for _name, size in root.category_bytes), sum(map(len, payloads))
            )

    def test_missing_config_root_is_distinct_and_does_not_create_it(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "not-created"
            inventory = UnifiedStorageInventoryService(
                build_profile_persona_avatar_roots(config_root=config)
            ).scan()
            self.assertTrue(inventory.complete)
            self.assertFalse(config.exists())
            self.assertEqual(inventory.roots[0].status, "not_created")
            self.assertEqual(inventory.roots[0].measured_bytes, 0)

    def test_formatter_fails_closed_for_unavailable_measurement(self):
        rows = format_profile_storage_inventory(SimpleNamespace(
            complete=False,
            roots=(SimpleNamespace(
                label="Assistant profiles, Personas and avatar assets",
                status="unavailable", measured_bytes=None,
                category_bytes=(), entry_count=None,
            ),),
        ))
        self.assertIn("usage unavailable", rows[0])
        self.assertIn("inventory incomplete", rows[1])
        self.assertNotIn("0.00 MB", " ".join(rows))

    def test_storage_review_wires_profile_inventory(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "app" / "core" / "storage_review_audit.py"
        ).read_text(encoding="utf-8")
        self.assertIn("build_profile_persona_avatar_roots()", source)
        self.assertIn("roots.extend(tuple(profile_roots)", source)
        self.assertIn("UnifiedStorageInventoryService(roots).scan()", source)


if __name__ == "__main__":
    unittest.main()
