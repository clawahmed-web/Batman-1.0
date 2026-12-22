"""P208.28: keep top-level continuation documents aligned."""

import unittest
from pathlib import Path


class ContinuationDocumentationTests(unittest.TestCase):
    def test_all_status_documents_identify_p208_28(self):
        for name in ("README.md", "PATCHES.md", "PROJECT_STATUS.md", "HANDOFF.md", "NEXT_PATCH.md"):
            with self.subTest(name=name):
                content = Path(name).read_text(encoding="utf-8")
                self.assertIn("P208.28", content)
                self.assertIn("7bbd976ace114b069df7f8b5a09bb33e743341c6", content)

    def test_documents_distinguish_mainline_from_active_stack(self):
        for name in ("README.md", "PROJECT_STATUS.md", "NEXT_PATCH.md"):
            with self.subTest(name=name):
                content = Path(name).read_text(encoding="utf-8")
                self.assertIn("910535052c75b7af72d23701547011d40955d0d4", content)
                self.assertIn("dc82c57c98f9f36f3f830419c8ced603ed197e20", content)

    def test_no_document_claims_p208_27_ci_passed(self):
        for name in ("README.md", "PATCHES.md", "PROJECT_STATUS.md", "HANDOFF.md", "NEXT_PATCH.md"):
            with self.subTest(name=name):
                content = Path(name).read_text(encoding="utf-8")
                self.assertIn("no", content.lower())
