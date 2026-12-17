import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from alpha.verify_alpha import extract_verified


class VerifyTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.zip = self.root / 'bundle.zip'
        self.dest = self.root / 'unpacked'
        self.files = {n: b'fixture' for n in ('app/main.py', 'app/LICENSE', 'app/requirements.txt', 'Launch-BATMAN.cmd')}

    def make_zip(self, extra=None, bad_checksum=False):
        sums = {n: hashlib.sha256(b).hexdigest() for n, b in self.files.items()}
        if bad_checksum:
            sums['app/main.py'] = '0' * 64
        with zipfile.ZipFile(self.zip, 'w') as z:
            for name, data in self.files.items():
                z.writestr(name, data)
            if extra:
                z.writestr(extra, b'fixture')
            z.writestr('ALPHA-SHA256.json', json.dumps(sums))

    def test_valid(self):
        self.make_zip()
        self.assertEqual(extract_verified(self.zip, self.dest), self.dest)
        self.assertEqual((self.dest / 'app/main.py').read_bytes(), b'fixture')

    def test_wrong_checksum(self):
        self.make_zip(bad_checksum=True)
        with self.assertRaises(ValueError):
            extract_verified(self.zip, self.dest)
        self.assertFalse(self.dest.exists())

    def test_extra(self):
        self.make_zip(extra='secret.txt')
        with self.assertRaises(ValueError):
            extract_verified(self.zip, self.dest)

    def test_traversal(self):
        self.files['app/../bad.txt'] = b'bad'
        self.make_zip()
        with self.assertRaises(ValueError):
            extract_verified(self.zip, self.dest)

    def test_existing_destination(self):
        self.make_zip()
        self.dest.mkdir()
        with self.assertRaises(ValueError):
            extract_verified(self.zip, self.dest)

    def test_case_collision(self):
        self.make_zip(extra='APP/MAIN.PY')
        with self.assertRaises(ValueError):
            extract_verified(self.zip, self.dest)
