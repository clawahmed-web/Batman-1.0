import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from alpha.build_alpha import build, EXTRA


class AlphaBuildTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / 'alpha.zip'
        self.names = ['app/main.py', 'app/LICENSE', 'app/requirements.txt', 'app/config/__init__.py', 'app/memory/memory_manager.py']
        for name in self.names + list(EXTRA):
            self.write(name, 'fixture')
        self.manifest()

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding='utf-8')

    def manifest(self):
        self.write('UPSTREAM_MANIFEST.json', json.dumps({'files': [{'path': n} for n in self.names]}))

    def test_bundle_and_checksums(self):
        build(self.root, self.out)
        with zipfile.ZipFile(self.out) as z:
            self.assertIsNone(z.testzip())
            for name, digest in json.loads(z.read('ALPHA-SHA256.json')).items():
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(), digest)
            self.assertIn('app/LICENSE', z.namelist())
            self.assertIn('app/core/profile_editor.py', z.namelist())
            self.assertIn('app/core/runtime_identity.py', z.namelist())
            self.assertIn('app/core/profile_voice_store.py', z.namelist())
            self.assertIn('app/core/avatar_profiles.py', z.namelist())
            # These modules are imported directly by app/main.py at startup.
            required_runtime = {
                'app/core/playback_output.py',
                'app/core/audio_health.py',
                'app/core/audio_liveness.py',
                'app/core/failure_classifier.py',
                'app/core/reconnect_backoff.py',
                'app/core/reconnect_requests.py',
                'app/core/runtime_shutdown.py',
                'app/core/supervisor_errors.py',
            }
            self.assertTrue(required_runtime <= set(z.namelist()))
            self.assertTrue(required_runtime <= set(EXTRA))
            for extension in EXTRA:
                self.assertIn(extension, z.namelist(), extension)
            self.assertIn(b'..\\.venv', z.read('Launch-BATMAN.cmd'))

    def test_ignores_unlisted_secrets(self):
        self.write('app/config/api_keys.json', 'secret fixture')
        self.write('app/memory/long_term.json', 'private fixture')
        build(self.root, self.out)
        with zipfile.ZipFile(self.out) as z:
            self.assertNotIn('app/config/api_keys.json', z.namelist())
            self.assertNotIn('app/memory/long_term.json', z.namelist())

    def test_rejects_manifest_secret(self):
        self.names.append('app/config/api_keys.json')
        self.manifest()
        with self.assertRaises(ValueError):
            build(self.root, self.out)

    def test_rejects_escape(self):
        self.names.append('app/../outside.txt')
        self.manifest()
        with self.assertRaises(ValueError):
            build(self.root, self.out)

    def test_missing_file(self):
        (self.root / 'app/main.py').unlink()
        with self.assertRaises(ValueError):
            build(self.root, self.out)

    def test_rejects_symlink(self):
        p = self.root / 'app/main.py'
        p.unlink()
        self.write('outside.txt', 'private fixture')
        try:
            p.symlink_to(self.root / 'outside.txt')
        except OSError:
            self.skipTest('symlinks unavailable')
        with self.assertRaises(ValueError):
            build(self.root, self.out)
