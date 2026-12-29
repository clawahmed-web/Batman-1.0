"""Installer patch 4: a model is installed only after the user accepted that file."""
import tempfile
import unittest
from pathlib import Path

from core import installer, installer_consent as consent


class ModelGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        (self.payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8")
        (self.payload / "models").mkdir()
        (self.payload / "models" / "level-a.gguf").write_bytes(b"\x00" * 2048)
        self.target = self.base / "installed"
        self.records = self.base / "records"

    def manifest(self):
        return {
            "version": 1,
            "files": [
                {"path": "app/main.py", "size": 16, "sha256": "a" * 64, "component": "app"},
                {"path": "models/level-a.gguf", "size": 2048, "sha256": "b" * 64, "component": "models"},
            ],
        }

    def test_terms_are_read_from_the_models_in_the_payload(self):
        terms = consent.terms_from_manifest(self.manifest(), {"level-a.gguf": {
            "source": "https://example.invalid/level-a", "licence": "apache-2.0"}})
        self.assertEqual(len(terms), 1)
        self.assertEqual(terms[0]["name"], "level-a.gguf")
        self.assertEqual(terms[0]["licence"], "apache-2.0")
        self.assertEqual(terms[0]["size"], 2048)

    def test_a_model_with_no_recorded_origin_is_still_shown_as_unknown(self):
        terms = consent.terms_from_manifest(self.manifest())
        self.assertEqual(terms[0]["source"], "not recorded")
        self.assertEqual(terms[0]["licence"], "unknown")

    def test_an_unknown_licence_is_refused_when_the_term_is_built(self):
        with self.assertRaises(consent.ConsentError):
            consent.term("x.gguf", path="models/x.gguf", size=1, sha256="c" * 64,
                         source="somewhere", licence="proprietary-ish")

    def test_a_term_must_say_where_the_model_came_from(self):
        with self.assertRaises(consent.ConsentError):
            consent.term("x.gguf", path="models/x.gguf", size=1, sha256="c" * 64,
                         source="  ", licence="mit")

    def test_installing_a_model_without_acceptance_is_refused_and_writes_nothing(self):
        with self.assertRaises(installer.InstallError) as caught:
            installer.install(self.payload, self.target, version="1.0")
        self.assertIn("models/level-a.gguf", str(caught.exception))
        self.assertFalse(self.target.exists())

    def test_accepting_the_exact_file_lets_the_install_through(self):
        digest = installer.install_manifest.file_digest(self.payload / "models" / "level-a.gguf")
        result = installer.install(self.payload, self.target, version="1.0", acceptance={digest})
        self.assertEqual(result["files_written"], 2)
        self.assertTrue((self.target / "models" / "level-a.gguf").is_file())

    def test_accepting_a_different_build_of_the_same_model_does_not_count(self):
        with self.assertRaises(installer.InstallError):
            installer.install(self.payload, self.target, version="1.0", acceptance={"f" * 64})

    def test_the_record_remembers_what_was_accepted_and_what_was_declined(self):
        terms = consent.terms_from_manifest(self.manifest())
        consent.record(self.records, accepted=[terms[0]], declined=[])
        self.assertEqual(consent.accepted_hashes(self.records), {"b" * 64})
        self.assertEqual(consent.pending(terms, self.records), [])

    def test_a_declined_model_stays_pending(self):
        terms = consent.terms_from_manifest(self.manifest())
        consent.record(self.records, accepted=[], declined=[terms[0]])
        self.assertEqual(consent.pending(terms, self.records), terms)
        self.assertEqual(consent.accepted_hashes(self.records), set())

    def test_no_record_yet_means_everything_is_pending(self):
        terms = consent.terms_from_manifest(self.manifest())
        self.assertEqual(consent.pending(terms, self.records), terms)

    def test_the_summary_line_carries_name_size_source_and_licence(self):
        terms = consent.terms_from_manifest(self.manifest(), {"level-a.gguf": {
            "source": "https://example.invalid/level-a", "licence": "apache-2.0"}})
        line = consent.summary(terms)[0]
        for piece in ("level-a.gguf", "MB", "https://example.invalid/level-a", "apache-2.0"):
            self.assertIn(piece, line)

    def test_an_unreadable_record_is_an_error_not_an_empty_acceptance(self):
        self.records.mkdir(parents=True)
        (self.records / consent.ACCEPTANCE_NAME).write_text("{not json", encoding="utf-8")
        with self.assertRaises(consent.ConsentError):
            consent.read(self.records)


if __name__ == "__main__":
    unittest.main()
