"""The suite must not depend on a library the bare CI job does not install.

The Windows alpha job runs the whole suite in a fresh interpreter *before* it installs
app/requirements.txt. Two libraries the app uses are not in that interpreter:
``cryptography`` and ``argon2``. A test module that imports either at the top and has
no skip guard therefore turns main red on both Windows jobs - which is exactly what
happened on 29 December with the vault tests.

This is a static check, so it costs nothing and catches the next one before it runs:
every test module that imports one of those libraries at module level must also say
what to do when it is missing (a skip guard, a ``try:`` import, or ``importorskip``).
"""
import re
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
OPTIONAL = ("cryptography", "argon2")
GUARD_WORDS = ("skipUnless", "skipIf", "importorskip", "try:")


def imports_the_library(text: str, name: str) -> bool:
    """True for an import of ``name`` at any indentation: a function-body import fails
    in the bare job just as surely as a top-level one."""
    return bool(re.search(rf"^\s*(from|import)\s+{name}\b", text, re.M))


class OptionalImportGuardTests(unittest.TestCase):
    def test_every_module_that_needs_an_optional_library_guards_it(self):
        offenders = []
        guarded = 0
        scanned = 0
        for path in sorted(TESTS.glob("*.py")):
            scanned += 1
            text = path.read_text(encoding="utf-8", errors="replace")
            needed = [name for name in OPTIONAL if imports_the_library(text, name)]
            if not needed:
                continue
            if any(word in text for word in GUARD_WORDS):
                guarded += 1
                continue
            offenders.append(f"{path.name} imports {', '.join(needed)} with no skip guard")
        self.assertEqual(offenders, [], "these modules would fail in the bare CI job:\n"
                                        + "\n".join(offenders))
        # A sanity check on the check itself: if the folder was not read, the empty
        # offender list means nothing.
        self.assertGreater(scanned, 100, "the scan did not read the tests folder")

    def test_the_scan_finds_a_module_that_imports_the_library(self):
        self.assertTrue(imports_the_library("from cryptography.hazmat import x\n", "cryptography"))
        self.assertTrue(imports_the_library("import argon2\n", "argon2"))
        # An import inside a function fails in the bare job too, so it counts.
        self.assertTrue(imports_the_library("def test_x():\n    import cryptography\n", "cryptography"))
        self.assertFalse(imports_the_library("import cryptographylike\n", "cryptography"))


if __name__ == "__main__":
    unittest.main()
