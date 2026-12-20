import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import paths, active_profile
from core.runtime_identity import runtime_profile, persona_instruction


class RuntimeIdentityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(runtime_profile.cache_clear)
        runtime_profile.cache_clear()
        self.addCleanup(patch.stopall)
        patch.object(paths, '_SOURCE_ROOT', Path(tmp.name)/'Batman').start()
        patch.object(paths, 'is_compiled', return_value=False).start()
        patch.dict('os.environ', {'LOCALAPPDATA': tmp.name}).start()

    def test_all_builtin_names_and_styles(self):
        for key in ('alfred','jarvis','edith','friday','ultron','vision','karen'):
            active_profile.select_profile(key)
            runtime_profile.cache_clear()
            p = runtime_profile()
            self.assertEqual(p.id, key)
            self.assertIn(p.display_name, persona_instruction(p))
            self.assertIn(p.persona, persona_instruction(p))
        self.assertIn('The user is Batman', persona_instruction(p))

    def test_restart_boundary(self):
        first = runtime_profile()
        active_profile.select_profile('vision')
        self.assertEqual(runtime_profile(), first)
        runtime_profile.cache_clear()
        self.assertEqual(runtime_profile().id, 'vision')


if __name__ == '__main__':
    unittest.main()
