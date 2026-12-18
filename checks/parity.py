"""Exercise the real memory, approval, plugin and wake code on temporary fixtures."""
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from core import cloud, confirm, plugin_loader
from memory import memory_manager as mem


class Integration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_bilingual_persistence_and_delete(self):
        with patch.object(mem, 'MEMORY_PATH', self.root / 'notes.json'):
            mem.remember('city', 'القاهرة')
            mem.remember('colour', 'turquoise')
            self.assertIn('القاهرة', mem.search_memory('city'))
            self.assertIn('turquoise', mem.format_memory_for_prompt(mem.load_memory()))
            mem.forget('city')
            self.assertNotIn('القاهرة', mem.format_memory_for_prompt(mem.load_memory()))
            self.assertEqual(mem.load_memory()['notes']['colour']['value'], 'turquoise')

    def test_confirmation_scoped_to_a_disposable_file(self):
        target = self.root / 'proof.txt'
        done = threading.Event()
        def run():
            target.write_text('approved', encoding='utf-8')
            done.set()
            return 'saved'
        confirm.bind(lambda *_: None, lambda: None)
        self.addCleanup(confirm.bind, None, None)
        for decision in (False, True):
            confirm.request('fixture', 'Save test note', 'Temporary file', run)
            self.assertFalse(target.exists())
            confirm.resolve(decision)
            if not decision:
                self.assertFalse(target.exists())
        self.assertTrue(done.wait(5))
        self.assertEqual(target.read_text(), 'approved')
        target.unlink()
        confirm.resolve(True)
        self.assertFalse(target.exists())

    def test_fixture_plugin_discovery_and_dispatch(self):
        (self.root / 'echo_fixture.py').write_text(
            'PLUGIN = dict(name="echo_fixture", description="Fixture echo", '
            'parameters=dict(type="OBJECT", properties={}))\n'
            'def run(parameters, player=None, session_memory=None):\n'
            '    return parameters["text"]\n', encoding='utf-8')
        with patch.object(plugin_loader, 'get_plugin_enabled', return_value=True):
            reg = plugin_loader.discover_plugins(self.root, set())
            self.assertTrue(reg.has('echo_fixture'))
            self.assertEqual(reg.run('echo_fixture', {'text':'أهلا'}), 'أهلا')
            self.assertFalse(plugin_loader.discover_plugins(
                self.root, {'echo_fixture'}).has('echo_fixture'))

    def test_wake_packet_only(self):
        with patch('socket.socket') as sock:
            self.assertEqual(cloud.magic_packet('02:00:00:00:00:01'),
                             bytes.fromhex('ff'*6 + '020000000001'*16))
            with self.assertRaises(ValueError):
                cloud.magic_packet('not-a-hardware-address')
            sock.assert_not_called()


if __name__ == '__main__':
    unittest.main(verbosity=2)
