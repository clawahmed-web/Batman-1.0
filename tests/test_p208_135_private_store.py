"""The private store: its own folder, sealed records, and no key written in the code.

What each test is for:

- the store refuses to live inside the normal storage, because a store you can reach from the
  ordinary app is not a boundary;
- it refuses to open without a key source, and there is no fallback key anywhere;
- what is on the disk is sealed: neither the title nor the body can be read from the file, and
  the file name says nothing either;
- a changed byte, a file copied over another, or the wrong key are each refused;
- a delete moves the record into old/ and keeps it;
- re-keying re-seals everything and the old key stops working;
- verify() reads the folder and names what does not hold.
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

from core import adult_mode_crypto as crypto
from core import private_store

try:
    import cryptography  # noqa: F401
    HAS_CRYPTO = True
except Exception:  # the encryption library is not installed on this machine
    HAS_CRYPTO = False


def record(title="the night at the harbour", body="what happened there stays there"):
    return {"title": title, "body": body}


class BoundaryTests(unittest.TestCase):
    def test_a_store_without_a_key_source_does_not_open(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(private_store.PrivateStoreError):
                private_store.PrivateStore(Path(folder) / "store")

    def test_a_store_inside_the_normal_storage_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(private_store.PrivateStoreError):
                private_store.PrivateStore(Path(folder) / "normal" / "store",
                                           source=crypto.InMemoryKeySource(),
                                           normal_root=Path(folder) / "normal")

    def test_the_store_is_its_own_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            store = private_store.PrivateStore(Path(folder) / "store",
                                               source=crypto.InMemoryKeySource(),
                                               normal_root=Path(folder) / "normal")
            self.assertTrue(store.root.is_dir())

    def test_a_record_id_that_is_not_an_id_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            store = private_store.PrivateStore(Path(folder) / "store",
                                               source=crypto.InMemoryKeySource())
            with self.assertRaises(private_store.PrivateStoreError):
                store.put(record(), record_id="../../escape")


@unittest.skipUnless(HAS_CRYPTO, "the encryption library is not installed")
class SealedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = crypto.InMemoryKeySource()
        self.store = private_store.PrivateStore(self.root / "store", source=self.source)

    def test_a_record_goes_in_and_comes_back(self):
        identifier = self.store.put(record())
        self.assertEqual(self.store.get(identifier), record())

    def test_nothing_readable_is_on_the_disk(self):
        identifier = self.store.put(record())
        raw = self.store.path_of(identifier).read_bytes()
        self.assertNotIn("harbour", raw.decode("utf-8", "ignore"))
        self.assertNotIn(b"stays there", raw)

    def test_the_file_name_says_nothing_about_the_record(self):
        identifier = self.store.put(record(title="a name nobody should see"))
        self.assertNotIn("name", self.store.path_of(identifier).name)
        self.assertEqual(len(identifier), 16)

    def test_a_listing_gives_ids_and_no_titles(self):
        self.store.put(record(title="first"))
        self.store.put(record(title="second"))
        self.assertEqual(len(self.store.ids()), 2)
        self.assertEqual(sorted(self.store.titles().values()), ["first", "second"])

    def test_a_changed_byte_is_refused(self):
        identifier = self.store.put(record())
        path = self.store.path_of(identifier)
        blob = bytearray(path.read_bytes())
        blob[-1] ^= 0x01
        path.write_bytes(bytes(blob))
        with self.assertRaises(crypto.CryptoError):
            self.store.get(identifier)

    def test_a_record_copied_over_another_does_not_open(self):
        first = self.store.put(record(title="first"))
        second = self.store.put(record(title="second"))
        self.store.path_of(second).write_bytes(self.store.path_of(first).read_bytes())
        with self.assertRaises(crypto.CryptoError):
            self.store.get(second)

    def test_the_wrong_key_does_not_open_it(self):
        identifier = self.store.put(record())
        other = private_store.PrivateStore(self.root / "store2",
                                           source=crypto.InMemoryKeySource())
        other.path_of(identifier).write_bytes(self.store.path_of(identifier).read_bytes())
        with self.assertRaises(crypto.CryptoError):
            other.get(identifier)

    @unittest.skipIf(os.name == "nt", "Windows has no POSIX mode bits; the profile's ACL is the "
                                      "protection there, and the key is wrapped by DPAPI")
    def test_the_file_is_private_to_the_user(self):
        identifier = self.store.put(record())
        mode = os.stat(self.store.path_of(identifier)).st_mode & 0o777
        self.assertEqual(mode, 0o600)


@unittest.skipUnless(HAS_CRYPTO, "the encryption library is not installed")
class KeepingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = crypto.InMemoryKeySource()
        self.store = private_store.PrivateStore(self.root / "store", source=self.source)

    def test_a_delete_moves_it_into_old(self):
        identifier = self.store.put(record())
        destination = self.store.delete(identifier)
        self.assertTrue(destination.is_file())
        self.assertFalse(self.store.path_of(identifier).is_file())
        self.assertEqual(self.store.ids(), ())
        self.assertIn("old", str(destination))

    def test_a_deleted_record_is_still_there_to_be_recovered(self):
        identifier = self.store.put(record())
        destination = self.store.delete(identifier)
        opened = crypto.open_sealed(destination.read_bytes(), source=self.source,
                                    aad=identifier.encode("utf-8"))
        self.assertEqual(json.loads(opened.decode("utf-8")), record())

    def test_deleting_something_that_is_not_there_says_so(self):
        with self.assertRaises(private_store.PrivateStoreError):
            self.store.delete("0" * 16)

    def test_re_keying_keeps_the_records_and_retires_the_old_key(self):
        first = self.store.put(record(title="first"))
        second = self.store.put(record(title="second"))
        new_source = crypto.InMemoryKeySource()
        self.assertEqual(self.store.rekey(new_source), 2)
        self.assertEqual(self.store.get(first), record(title="first"))
        self.assertEqual(self.store.get(second), record(title="second"))
        stale = private_store.PrivateStore(self.root / "store3", source=self.source)
        stale.path_of(first).write_bytes(self.store.path_of(first).read_bytes())
        with self.assertRaises(crypto.CryptoError):
            stale.get(first)


@unittest.skipUnless(HAS_CRYPTO, "the encryption library is not installed")
class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = private_store.PrivateStore(self.root / "store",
                                               source=crypto.InMemoryKeySource())

    def test_a_sound_store_verifies(self):
        self.store.put(record())
        self.store.put(record(title="another"))
        report = self.store.verify()
        self.assertEqual(report["records"], 2)
        self.assertEqual(report["opened"], 2)
        self.assertEqual(report["problems"], [])

    def test_a_plaintext_file_dropped_in_the_store_is_named(self):
        self.store.put(record())
        (self.store.root / "notes.txt").write_text("what happened", encoding="utf-8")
        problems = self.store.verify()["problems"]
        self.assertTrue(problems)
        self.assertEqual(problems[0]["file"], "notes.txt")

    def test_a_record_that_does_not_open_is_named(self):
        identifier = self.store.put(record())
        path = self.store.path_of(identifier)
        path.write_bytes(path.read_bytes()[:-2])
        problems = self.store.verify()["problems"]
        self.assertTrue(problems)
        self.assertEqual(problems[0]["file"], path.name)


if __name__ == "__main__":
    unittest.main()
