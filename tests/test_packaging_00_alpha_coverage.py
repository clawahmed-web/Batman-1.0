"""The source alpha must carry every module the source tree has.

The alpha's file list is UPSTREAM_MANIFEST.json plus a hand-kept EXTRA list in
alpha/build_alpha.py. A module added to app/ and not added to EXTRA ships missing,
and the Windows smoke run then dies on an import that only exists in the source tree
- which is how the installer and security modules were caught on 29 December.

The rule now: the build refuses to produce a zip that leaves a module behind, and this
test asks the same question from the tree, so it fails in the ordinary suite instead of
in a Windows job.
"""
import json
import re
import unittest
from pathlib import Path

from alpha import build_alpha

ROOT = Path(__file__).resolve().parent.parent


def packaged_names() -> set:
    manifest = json.loads((ROOT / "UPSTREAM_MANIFEST.json").read_text(encoding="utf-8"))
    names = {entry["path"] for entry in manifest["files"]}
    source = (ROOT / "alpha" / "build_alpha.py").read_text(encoding="utf-8")
    names |= set(re.findall(r"'(app/[^']+)'", source))
    return names


class AlphaCoverageTests(unittest.TestCase):
    def test_every_module_in_the_tree_is_in_the_alpha(self):
        missing = build_alpha.unpackaged_modules(ROOT, packaged_names())
        self.assertEqual(missing, [], "these modules exist but would be missing from the alpha: "
                                      + ", ".join(missing))

    def test_the_check_notices_a_module_that_was_left_out(self):
        names = packaged_names()
        names.discard("app/core/audit_log.py")
        missing = build_alpha.unpackaged_modules(ROOT, names)
        self.assertIn("app/core/audit_log.py", missing)


if __name__ == "__main__":
    unittest.main()
