import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from profiles import defaults
from profile_store import load_profiles, save_profiles

class StoreTest(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'profiles.json'
            rows = load_profiles(p)
            rows['jarvis'] = replace(rows['jarvis'], display_name='باتمان')
            save_profiles(p, rows)
            self.assertEqual(load_profiles(p), rows)
    def test_invalid_preserves_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'profiles.json'
            save_profiles(p, defaults())
            before = p.read_bytes()
            with self.assertRaises(ValueError):
                save_profiles(p, {})
            self.assertEqual(p.read_bytes(), before)
    def test_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'profiles.json'
            p.write_text('[{"id":"jarvis","display_name":"A","persona":"B"},{"id":"jarvis","display_name":"C","persona":"D"}]')
            with self.assertRaises(ValueError):
                load_profiles(p)
