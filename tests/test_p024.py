import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from core import paths, assistant_profiles as profiles


class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.mark = self.root / 'Mark-LVIII' / 'app'
        self.batman = self.root / 'Batman-1.0' / 'app'
        self.original = self.mark / 'config' / 'api_keys.json'
        self.original.parent.mkdir(parents=True)
        self.original.write_text('original fixture')
        self.addCleanup(patch.stopall)
        patch.dict('os.environ', {'LOCALAPPDATA': str(self.root)}).start()
        patch.object(paths, '_SOURCE_ROOT', self.batman).start()
        patch.object(paths, 'is_compiled', return_value=False).start()

    def test_paths(self):
        self.assertEqual(paths.APP_ID, 'Batman')
        self.assertEqual(paths.LEGACY_APP_IDS, ())
        self.assertEqual(paths.api_keys_file(), self.batman / 'config/api_keys.json')
        self.assertEqual(paths.memory_dir(), self.batman / 'memory')
        self.assertEqual(paths.resource('core', 'prompt.txt'), self.batman / 'core/prompt.txt')

    def test_startup_registry(self):
        self.assertEqual(set(profiles.initialize_profiles()), {'alfred','jarvis','edith','friday','ultron','vision','karen'})
        self.assertTrue((self.batman / 'config/batman_profiles.json').is_file())
        self.assertEqual(self.original.read_text(), 'original fixture')

    def test_persistent_rename(self):
        rows = profiles.initialize_profiles()
        rows['jarvis'] = replace(rows['jarvis'], display_name='باتمان')
        profiles.save_profiles(self.batman / 'config/batman_profiles.json', rows)
        self.assertEqual(profiles.initialize_profiles(), rows)

    def test_corrupt_store_preserved(self):
        path = self.batman / 'config/batman_profiles.json'
        profiles.initialize_profiles()
        path.write_text('invalid json')
        with self.assertRaises(ValueError):
            profiles.initialize_profiles()
        self.assertEqual(path.read_text(), 'invalid json')

    def test_mark_guard(self):
        with patch.object(paths, '_SOURCE_ROOT', self.mark):
            with self.assertRaises(RuntimeError):
                profiles.initialize_profiles()
        self.assertFalse((self.mark / 'config/batman_profiles.json').exists())

    def test_frozen_root(self):
        with patch.object(paths, 'is_compiled', return_value=True), patch.object(paths.sys, 'executable', str(self.batman / 'Batman.exe')):
            self.assertEqual(paths.data_dir(), self.batman.resolve())
            profiles.initialize_profiles()

    def test_invalid_save_preserved(self):
        profiles.initialize_profiles()
        path = self.batman / 'config/batman_profiles.json'
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            profiles.save_profiles(path, {})
        self.assertEqual(path.read_bytes(), before)

    def test_duplicate_rejected(self):
        path = self.batman / 'config/batman_profiles.json'
        profiles.initialize_profiles()
        path.write_text('[{"id":"jarvis","display_name":"A","persona":"B"},{"id":"jarvis","display_name":"C","persona":"D"}]')
        with self.assertRaises(ValueError):
            profiles.initialize_profiles()


if __name__ == '__main__':
    unittest.main()
