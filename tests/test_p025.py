import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from dataclasses import replace
from core import paths, assistant_profiles as profiles, active_profile as active


class ActiveProfileTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, '_SOURCE_ROOT', self.root / 'Batman').start()
        patch.object(paths, 'is_compiled', return_value=False).start()
        patch.dict('os.environ', {'LOCALAPPDATA': str(self.root)}).start()

    def test_default(self):
        self.assertEqual(active.get_active_profile().id, 'jarvis')

    def test_all_profiles_persist(self):
        for key in profiles.defaults():
            self.assertEqual(active.select_profile(key).id, key)
            self.assertEqual(active.get_active_profile().id, key)

    def test_rename_keeps_selection(self):
        active.select_profile('edith')
        rows = profiles.initialize_profiles()
        rows['edith'] = replace(rows['edith'], display_name='إيديث')
        profiles.save_profiles(paths.config_dir() / 'batman_profiles.json', rows)
        self.assertEqual(active.get_active_profile().display_name, 'إيديث')

    def test_unknown_preserves_selection(self):
        active.select_profile('friday')
        for bad in ('not-real', '../mark', None, []):
            with self.assertRaises(ValueError):
                active.select_profile(bad)
        self.assertEqual(active.get_active_profile().id, 'friday')

    def test_corruption_preserved(self):
        active.select_profile('vision')
        path = paths.config_dir() / 'batman_active_profile.json'
        path.write_text('broken')
        with self.assertRaises(ValueError):
            active.get_active_profile()
        self.assertEqual(path.read_text(), 'broken')

    def test_mark_guard(self):
        with patch.object(paths, '_SOURCE_ROOT', self.root / 'Mark-LVIII' / 'app'):
            with self.assertRaises(RuntimeError):
                active.select_profile('karen')
            self.assertFalse(paths.config_dir().exists())


if __name__ == '__main__':
    unittest.main()
