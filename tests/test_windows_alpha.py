import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from windows_alpha import build


class PortableTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / 'a fresh copy'
        self.output = self.base / 'alpha.zip'
        for name in build.REQUIRED:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'fixture')
        self.exe = self.root / 'BATMAN.exe'
        # Header fixture for structural checks only. The native test runs on Windows.
        header = bytearray(256)
        header[:2] = b'MZ'
        header[60] = 96
        header[96:102] = bytes.fromhex('504500006486')
        header[120:122] = bytes.fromhex('0b02')
        header[188] = 2
        self.exe.write_bytes(header)

    def test_full_layout_and_checksums(self):
        build.archive(self.root, self.output)
        with zipfile.ZipFile(self.output) as z:
            manifest = json.loads(z.read('BATMAN-Alpha/SHA256.json'))
            self.assertEqual(set(manifest), set(build.REQUIRED))
            self.assertIn('app/core/profile_voice_store.py', manifest)
            for name, digest in manifest.items():
                self.assertEqual(hashlib.sha256(z.read('BATMAN-Alpha/' + name)).hexdigest(), digest)
        self.assertEqual(self.output.with_suffix('.zip.sha256').read_text().split()[0],
                         build.sha(self.output))

    def test_reject_non_gui_or_wrong_architecture(self):
        for index in (0, 100, 120, 188):
            original = self.exe.read_bytes()
            self.exe.write_bytes(original[:index] + b'!' + original[index+1:])
            with self.assertRaises(ValueError):
                build.check_launcher(self.exe)
            self.exe.write_bytes(original)

    def test_missing_assets_or_licenses(self):
        for name in ('app/LICENSE', 'app/core/face_model.obj', 'runtime/LICENSE.txt',
                     'runtime/Lib/site-packages/PyQt6/Qt6/plugins/platforms/qwindows.dll',
                     'runtime/Lib/site-packages/PyQt6/QtWebEngineWidgets.pyd'):
            with self.subTest(name=name):
                (self.root / name).unlink()
                with self.assertRaises(ValueError):
                    build.archive(self.root, self.output)
                (self.root / name).write_bytes(b'fixture')

    def test_user_files_excluded(self):
        for name in ('api_keys.json', 'batman_profiles.json', '.env', 'pyvenv.cfg'):
            path = self.root / 'app/config' / name
            path.touch()
            with self.assertRaises(ValueError):
                build.archive(self.root, self.output)
            path.unlink()

    def test_refuse_global_environment(self):
        with self.assertRaises(ValueError):
            build.copy_runtime(self.root, self.root, self.base / 'target')

    def test_only_clean_venv_site_packages(self):
        python, env = self.base / 'python', self.base / 'env'
        for folder in (python, env):
            (folder / 'Lib/site-packages').mkdir(parents=True)
        (python / 'DLLs').mkdir()
        for name in ('python.exe', 'pythonw.exe', 'python312.dll', 'python3.dll', 'LICENSE.txt',
                     'Lib/site-packages/host.py'):
            (python / name).touch()
        (env / 'Lib/site-packages/wanted.py').touch()
        target = self.base / 'runtime'
        build.copy_runtime(python, env, target)
        self.assertTrue((target / 'Lib/site-packages/wanted.py').exists())
        self.assertFalse((target / 'Lib/site-packages/host.py').exists())
        self.assertNotIn(str(python), (target / 'python312._pth').read_text())

    def test_smoke_waits_for_batman_window_not_legacy_mark_title(self):
        script = Path(__file__).resolve().parents[1] / 'windows_alpha' / 'smoke.ps1'
        source = script.read_text(encoding='utf-8')
        self.assertIn("'*BATMAN 1.0*'", source)
        self.assertNotIn("'*MARK LVIII*'", source)

    def test_smoke_validates_builtin_profile_ids_not_fixed_count(self):
        script = Path(__file__).resolve().parents[1] / 'windows_alpha' / 'smoke.ps1'
        source = script.read_text(encoding='utf-8')
        for profile_id in ('alfred', 'jarvis', 'edith', 'friday', 'ultron', 'vision', 'karen'):
            self.assertIn(f"'{profile_id}'", source)
        self.assertIn('$missingProfileIds.Count -gt 0', source)
        self.assertNotIn('$rows.Count -ne 6', source)
