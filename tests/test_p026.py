import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch
from core import paths, assistant_profiles as profiles, active_profile as active
from core.profile_editor import edit_profile
from profile_cli import main


class EditorTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(patch.stopall)
        patch.object(paths, '_SOURCE_ROOT', self.root / 'Batman').start()
        patch.object(paths, 'is_compiled', return_value=False).start()
        patch.dict('os.environ', {'LOCALAPPDATA': str(self.root)}).start()

    def test_edit_preserves_identity_and_other_profiles(self):
        before = profiles.initialize_profiles()
        active.select_profile('edith')
        p = edit_profile('edith', display_name=' إيديث ', persona='Friendly')
        after = profiles.initialize_profiles()
        self.assertEqual((p.id, p.display_name, p.persona), ('edith', 'إيديث', 'Friendly'))
        self.assertEqual(active.get_active_profile(), p)
        self.assertEqual({k:v for k,v in before.items() if k != 'edith'}, {k:v for k,v in after.items() if k != 'edith'})

    def test_partial_edit(self):
        old = profiles.initialize_profiles()['vision']
        self.assertEqual(edit_profile('vision', persona='Analyst').display_name, old.display_name)

    def test_invalid_preserves_bytes(self):
        profiles.initialize_profiles()
        path = paths.config_dir() / 'batman_profiles.json'
        before = path.read_bytes()
        for kwargs in ({'display_name':''}, {'persona':None}, {'display_name':'x'*65}, {'persona':'a\n b'}):
            with self.assertRaises(ValueError):
                edit_profile('jarvis', **kwargs)
            self.assertEqual(path.read_bytes(), before)
        with self.assertRaises(ValueError):
            edit_profile('../mark', display_name='X')
        self.assertEqual(path.read_bytes(), before)

    def test_cli_edit_select_list(self):
        def run(*args):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(list(args)), 0)
            return json.loads(out.getvalue())
        self.assertEqual(len(run('list')), len(profiles.defaults()))
        self.assertEqual(run('edit', 'karen', '--name', 'كارين')['display_name'], 'كارين')
        self.assertEqual(run('select', 'karen')['id'], 'karen')
        self.assertEqual(run('active')['display_name'], 'كارين')

    def test_cli_invalid(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            main(['select', 'missing'])
        self.assertEqual(e.exception.code, 2)

    def test_mark_guard(self):
        with patch.object(paths, '_SOURCE_ROOT', self.root / 'Mark-LVIII' / 'app'):
            with self.assertRaises(RuntimeError):
                edit_profile('jarvis', display_name='X')
            self.assertFalse(paths.config_dir().exists())


if __name__ == '__main__':
    unittest.main()
