import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import paths
from memory import memory_manager as memory
from core.assistant_profiles import initialize_profiles


class ProfileMemoryIsolationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, '_SOURCE_ROOT', self.root / 'Batman').start()
        patch.object(paths, 'is_compiled', return_value=False).start()
        patch.dict('os.environ', {'LOCALAPPDATA': str(self.root)}).start()
        initialize_profiles()
        self.memory_root = paths.memory_dir()
        self.legacy = self.memory_root / 'long_term.json'

    def test_legacy_memory_is_copied_only_to_jarvis_and_preserved(self):
        self.legacy.parent.mkdir(parents=True, exist_ok=True)
        original = json.dumps({
            'identity': {'name': {'value': 'Owner', 'updated': '2026-12-19'}},
            'projects': {'batman': {'value': 'legacy data', 'updated': '2026-12-19'}},
            'sessions': [{'date': '2026-12-19', 'summary': 'legacy session'}],
        }, ensure_ascii=False).encode('utf-8')
        self.legacy.write_bytes(original)
        jarvis = memory.load_memory('jarvis')
        self.assertEqual(jarvis['identity']['name']['value'], 'Owner')
        self.assertEqual(jarvis['projects']['batman']['value'], 'legacy data')
        self.assertEqual(self.legacy.read_bytes(), original)
        target = self.memory_root / 'profiles' / 'jarvis' / 'long_term.json'
        self.assertEqual(json.loads(target.read_text(encoding='utf-8'))['sessions'][0]['summary'], 'legacy session')
        self.assertEqual(memory.load_memory('edith')['identity'], {})
        self.assertFalse((self.memory_root / 'profiles' / 'edith' / 'long_term.json').exists())

    def test_reads_writes_search_and_forget_are_isolated(self):
        memory.update_memory({'notes': {'private_fact': {'value': 'JARVIS ONLY'}}}, 'jarvis')
        memory.update_memory({'notes': {'private_fact': {'value': 'EDITH ONLY'}}}, 'edith')
        self.assertIn('JARVIS ONLY', memory.search_memory('private_fact', profile_id='jarvis'))
        self.assertNotIn('JARVIS ONLY', memory.search_memory('private_fact', profile_id='edith'))
        self.assertIn('EDITH ONLY', memory.search_memory('private_fact', profile_id='edith'))
        self.assertNotIn('EDITH ONLY', memory.search_memory('private_fact', profile_id='jarvis'))
        memory.forget('private_fact', 'notes', 'edith')
        self.assertIn('JARVIS ONLY', memory.search_memory('private_fact', profile_id='jarvis'))
        self.assertNotIn('private_fact', str(memory.all_entries_for_ui('edith')))

    def test_session_summaries_are_isolated_and_consumed_per_profile(self):
        memory.save_session_summary('Jarvis session', 'English', 'jarvis')
        memory.save_session_summary('Edith session', 'Arabic', 'edith')
        self.assertEqual(memory.pop_last_session('jarvis')['summary'], 'Jarvis session')
        self.assertEqual(memory.pop_last_session('jarvis'), None)
        self.assertEqual(memory.pop_last_session('edith')['summary'], 'Edith session')

    def test_invalid_profile_id_cannot_escape_memory_root(self):
        for invalid in ('../Mark-LVIII', '..', '', 'missing-profile'):
            with self.assertRaises(ValueError):
                memory.load_memory(invalid)

    def test_profile_paths_are_distinct_and_under_app_memory(self):
        jarvis = memory.memory_path_for_profile('jarvis')
        friday = memory.memory_path_for_profile('friday')
        self.assertNotEqual(jarvis, friday)
        self.assertEqual(jarvis.parent.name, 'jarvis')
        self.assertEqual(friday.parent.name, 'friday')
        self.assertTrue(jarvis.is_relative_to(self.memory_root))
        self.assertTrue(friday.is_relative_to(self.memory_root))


if __name__ == '__main__':
    unittest.main()
