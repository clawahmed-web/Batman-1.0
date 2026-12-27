"""P208.55: strict Persona restore preserves existing library data."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import persona_library
from core.persona_library import SavedPersona
from core.profile_asset_export import export_saved_persona
from core.profile_asset_import import (
    MAX_PERSONA_EXPORT_BYTES,
    PersonaImportError,
    import_saved_persona_export,
)


class PersonaImportRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="batman-p208-55-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = self.root / "config"
        self.config.mkdir()
        self.source_dir = self.root / "exports"
        self.source_dir.mkdir()
        self.config_patch = patch.object(persona_library, "config_dir", return_value=self.config)
        self.isolation_patch = patch.object(persona_library, "assert_isolated_install")
        self.config_patch.start()
        self.isolation_patch.start()
        self.addCleanup(self.config_patch.stop)
        self.addCleanup(self.isolation_patch.stop)
        self.record = {
            "id": "research-analyst",
            "name": "Research Analyst",
            "instructions": "Be precise and cite evidence.",
            "description": "Imported custom Persona",
            "source_preset_id": "research-preset",
        }
        self.source = self.source_dir / "research-analyst.json"
        self.write_export(self.record, self.source)

    def write_export(self, record, path=None, *, format_name="batman.saved-persona.v1"):
        target = path or self.source
        target.write_text(json.dumps(
            {"format": format_name, "persona": record},
            ensure_ascii=False,
        ), encoding="utf-8")
        return target

    def test_round_trip_restores_exact_persona_identity_and_provenance(self):
        result = import_saved_persona_export(self.source)
        self.assertEqual(result.persona, SavedPersona(**self.record))
        self.assertEqual(result.source_bytes, self.source.stat().st_size)
        self.assertEqual(len(result.source_sha256), 64)
        self.assertTrue(self.source.is_file())
        self.assertEqual(persona_library.get_saved_persona("research-analyst"), result.persona)

    def test_maximum_valid_unicode_persona_export_round_trips_within_import_limit(self):
        persona = SavedPersona(
            "unicode-persona",
            "😀" * 64,
            "🧠" * 4000,
            "🧩" * 240,
            "",
        )
        unicode_export = self.source_dir / "unicode-persona.json"
        exported = export_saved_persona(
            persona.id, unicode_export,
            persona_getter=lambda key: persona,
            managed_root=self.config,
        )
        self.assertGreater(exported.bytes_written, 16 * 1024)
        result = import_saved_persona_export(unicode_export)
        self.assertEqual(result.persona, persona)

    def test_duplicate_identity_is_refused_without_overwriting_existing_persona(self):
        existing = persona_library.save_persona(
            "Original Research Analyst", "Keep the original instructions.",
            persona_id=None,
        )
        # Force the incoming stable ID to collide with a real saved record.
        self.record["id"] = existing.id
        self.write_export(self.record)
        before = persona_library.get_saved_persona(existing.id)
        with self.assertRaisesRegex(PersonaImportError, "ID already exists"):
            import_saved_persona_export(self.source)
        self.assertEqual(persona_library.get_saved_persona(existing.id), before)
        self.assertTrue(self.source.exists())

    def test_duplicate_name_is_refused_without_adding_a_second_record(self):
        persona_library.save_persona("Research Analyst", "Existing content.")
        before = persona_library.list_saved_personas()
        with self.assertRaisesRegex(PersonaImportError, "name already exists"):
            import_saved_persona_export(self.source, persona_id_override="different-analyst")
        self.assertEqual(persona_library.list_saved_personas(), before)

    def test_explicit_identity_and_name_override_resolve_conflicts_without_overwrite(self):
        existing = persona_library.save_persona("Research Analyst", "Keep me.")
        result = import_saved_persona_export(
            self.source, name_override="  Research Analyst Copy  ",
            persona_id_override="research-analyst-copy",
        )
        self.assertEqual(result.persona.name, "Research Analyst Copy")
        self.assertEqual(result.persona.id, "research-analyst-copy")
        self.assertEqual(persona_library.get_saved_persona(existing.id).instructions, "Keep me.")

    def test_unsupported_export_version_is_rejected(self):
        self.write_export(self.record, format_name="batman.saved-persona.v99")
        with self.assertRaisesRegex(PersonaImportError, "Unsupported"):
            import_saved_persona_export(self.source)
        self.assertEqual(persona_library.list_saved_personas(), ())

    def test_unknown_envelope_and_persona_fields_are_rejected(self):
        self.write_export({**self.record, "api_key": "not-exportable"})
        with self.assertRaises(PersonaImportError):
            import_saved_persona_export(self.source)
        self.assertEqual(persona_library.list_saved_personas(), ())

    def test_duplicate_json_keys_are_rejected(self):
        self.source.write_text(
            '{"format":"batman.saved-persona.v1","format":"other","persona":{}}',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(PersonaImportError, "Duplicate"):
            import_saved_persona_export(self.source)
        self.assertEqual(persona_library.list_saved_personas(), ())

    def test_invalid_persona_id_and_source_provenance_are_rejected(self):
        for key, value in (("id", "../outside"), ("source_preset_id", "../outside")):
            with self.subTest(key=key):
                record = dict(self.record)
                record[key] = value
                self.write_export(record)
                with self.assertRaises(PersonaImportError):
                    import_saved_persona_export(self.source)
        self.assertEqual(persona_library.list_saved_personas(), ())

    def test_oversized_export_is_rejected_before_json_parsing(self):
        self.source.write_bytes(b" " * (MAX_PERSONA_EXPORT_BYTES + 1))
        with self.assertRaisesRegex(PersonaImportError, "size limit"):
            import_saved_persona_export(self.source)
        self.assertEqual(persona_library.list_saved_personas(), ())

    def test_empty_export_is_rejected(self):
        self.source.write_bytes(b"")
        with self.assertRaisesRegex(PersonaImportError, "empty"):
            import_saved_persona_export(self.source)

    def test_symlinked_source_is_rejected_without_following_target(self):
        outside = self.source_dir / "outside.json"
        outside.write_bytes(self.source.read_bytes())
        link = self.source_dir / "linked.json"
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable")
        with self.assertRaises(PersonaImportError):
            import_saved_persona_export(link)
        self.assertTrue(outside.exists())
        self.assertEqual(persona_library.list_saved_personas(), ())

    def test_relative_parent_traversal_and_wrong_extension_are_rejected(self):
        for path in ("relative.json", self.source_dir / ".." / "outside.json",
                     self.source_dir / "wrong.txt"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    import_saved_persona_export(path)
        self.assertEqual(persona_library.list_saved_personas(), ())

    def test_invalid_override_is_rejected_without_mutating_library(self):
        with self.assertRaises(ValueError):
            import_saved_persona_export(self.source, persona_id_override="../id")
        with self.assertRaises(ValueError):
            import_saved_persona_export(self.source, name_override="\x00bad")
        self.assertEqual(persona_library.list_saved_personas(), ())

    def test_corrupt_existing_library_is_not_replaced(self):
        store = self.config / "batman_persona_library.json"
        store.write_text("{broken", encoding="utf-8")
        before = store.read_bytes()
        with self.assertRaises(PersonaImportError):
            import_saved_persona_export(self.source)
        self.assertEqual(store.read_bytes(), before)

    def test_symlinked_persona_library_store_is_refused_without_touching_target(self):
        store = self.config / "batman_persona_library.json"
        outside = self.root / "outside-personas.json"
        outside.write_text("[]", encoding="utf-8")
        try:
            store.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable")
        before = outside.read_bytes()
        with self.assertRaisesRegex(PersonaImportError, "symbolic link"):
            import_saved_persona_export(self.source)
        self.assertEqual(outside.read_bytes(), before)
        self.assertTrue(store.is_symlink())

    def test_capacity_limit_refuses_import_without_pruning_existing_personas(self):
        for index in range(persona_library.MAX_PERSONAS):
            persona_library.save_persona(f"Persona {index}", f"Instructions {index}.")
        before = persona_library.list_saved_personas()
        with self.assertRaisesRegex(PersonaImportError, "At most"):
            import_saved_persona_export(self.source)
        self.assertEqual(persona_library.list_saved_personas(), before)

    def test_ui_requires_explicit_default_no_confirmation_and_never_deletes(self):
        ui = (Path(__file__).resolve().parents[1] / "app" / "gui" /
              "profile_asset_review_dialog.py").read_text(encoding="utf-8")
        self.assertIn("IMPORT SAVED PERSONA JSON", ui)
        self.assertIn("import_saved_persona_export(filename)", ui)
        self.assertIn("Confirm Persona restore", ui)
        self.assertIn("QMessageBox.StandardButton.No", ui)
        self.assertIn("QMessageBox.StandardButton.Yes", ui)
        self.assertNotIn(".unlink(", ui)
        self.assertNotIn("shutil.rmtree", ui)


if __name__ == "__main__":
    unittest.main()
