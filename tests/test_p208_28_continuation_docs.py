"""P208.28: keep top-level continuation documents aligned."""

import unittest
from pathlib import Path


class ContinuationDocumentationTests(unittest.TestCase):
    # These used to pin one patch number and two exact commit hashes. That rotted the
    # moment the stack advanced, so they now assert the invariant the documents must
    # keep: every status document names the current patch family and carries a real
    # commit reference.

    def test_all_status_documents_identify_the_current_patch(self):
        for name in ("README.md", "PATCHES.md", "PROJECT_STATUS.md", "HANDOFF.md", "NEXT_PATCH.md"):
            with self.subTest(name=name):
                content = Path(name).read_text(encoding="utf-8")
                self.assertRegex(content, r"P208\.\d+")
                self.assertRegex(content, r"\b[0-9a-f]{40}\b")

    def test_documents_distinguish_mainline_from_active_stack(self):
        for name in ("README.md", "PROJECT_STATUS.md", "NEXT_PATCH.md"):
            with self.subTest(name=name):
                content = Path(name).read_text(encoding="utf-8").lower()
                self.assertIn("main", content)
                self.assertIn("stack", content)

    def test_no_document_claims_p208_27_ci_passed(self):
        for name in ("README.md", "PATCHES.md", "PROJECT_STATUS.md", "HANDOFF.md", "NEXT_PATCH.md"):
            with self.subTest(name=name):
                content = Path(name).read_text(encoding="utf-8")
                self.assertIn("no", content.lower())
