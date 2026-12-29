"""Installer patch 11: an update never writes over what belongs to the user.

An install folder holds the payload and it holds the user's own files - settings and
profiles, conversations and task history, API keys. A newer version replaces the
payload. It must not touch the rest, and it must not carry those files in its payload
either.

The rules this test holds:

- a path under app/config, app/memory or app/keys is user data, whatever it is called;
- an update whose payload carries a user file is refused, and nothing is changed;
- before an update copies anything, every user file goes into
  old/<version>/user-data/, and the live file stays exactly as it was;
- the journal says which files were preserved, so a rollback can find them.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import installer, installer_update as update, user_data


class UserDataTests(unittest.TestCase):
    def test_the_three_user_folders_are_user_data_and_the_payload_is_not(self):
        self.assertTrue(user_data.is_user_data("app/config/batman_profiles.json"))
        self.assertTrue(user_data.is_user_data("app/memory/task_history.sqlite3"))
        self.assertTrue(user_data.is_user_data("app/keys/api.json"))
        self.assertFalse(user_data.is_user_data("app/main.py"))
        self.assertFalse(user_data.is_user_data("app/configx/file.json"))
        self.assertFalse(user_data.is_user_data("app/core/config.py"))

    def test_a_windows_path_is_still_user_data(self):
        self.assertTrue(user_data.is_user_data("app\\memory\\task_history.sqlite3"))


class UpdateKeepsUserDataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        self.write_payload("app/main.py", "print('batman 1.0')\n")
        self.target = self.base / "installed"
        installer.install(self.payload, self.target, version="1.0")
        # What a used install looks like: settings, history and keys of the user.
        self.write_target("app/config/batman_profiles.json", '{"theme": "night"}\n')
        self.write_target("app/memory/task_history.sqlite3", "not really sqlite\n")
        self.write_target("app/keys/api.json", '{"openai": "sk-test"}\n')

    def write_payload(self, relative, text):
        path = self.payload / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def write_target(self, relative, text):
        path = self.target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def test_a_payload_that_carries_user_files_is_refused(self):
        self.write_payload("app/config/batman_profiles.json", '{"theme": "day"}\n')
        self.write_payload("app/main.py", "print('batman 1.1')\n")
        with self.assertRaises(user_data.UserDataError) as raised:
            update.plan(self.target, self.payload, version="1.1")
        self.assertIn("app/config/batman_profiles.json", str(raised.exception))
        self.assertEqual((self.target / "app" / "config" / "batman_profiles.json").read_text(encoding="utf-8"),
                         '{"theme": "night"}\n')

    def test_an_update_keeps_every_user_file_and_writes_none_of_them(self):
        self.write_payload("app/main.py", "print('batman 1.1')\n")
        result = update.update(self.target, self.payload, version="1.1")
        self.assertEqual(result["version"], "1.1")
        self.assertEqual(result["user_data"], ["app/config/batman_profiles.json",
                                               "app/memory/task_history.sqlite3",
                                               "app/keys/api.json"])
        self.assertEqual((self.target / "app" / "config" / "batman_profiles.json").read_text(encoding="utf-8"),
                         '{"theme": "night"}\n')
        self.assertEqual((self.target / "app" / "keys" / "api.json").read_text(encoding="utf-8"),
                         '{"openai": "sk-test"}\n')

    def test_the_preserved_copies_sit_under_old_and_match(self):
        self.write_payload("app/main.py", "print('batman 1.1')\n")
        update.update(self.target, self.payload, version="1.1")
        kept = self.target / "old" / "1.0" / "user-data" / "app" / "keys" / "api.json"
        self.assertTrue(kept.is_file())
        self.assertEqual(kept.read_text(encoding="utf-8"), '{"openai": "sk-test"}\n')

    def test_the_journal_names_what_was_preserved(self):
        self.write_payload("app/main.py", "print('batman 1.1')\n")
        result = update.update(self.target, self.payload, version="1.1")
        journal = json.loads(Path(result["journal"]).read_text(encoding="utf-8"))
        self.assertTrue(journal["finished"])
        self.assertIn("app/memory/task_history.sqlite3", journal["user_data"])

    def test_a_noop_update_preserves_nothing_and_writes_nothing(self):
        result = update.update(self.target, self.payload, version="1.0")
        self.assertTrue(result["noop"])
        self.assertEqual(result["user_data"], [])
        self.assertFalse((self.target / "old").exists())


if __name__ == "__main__":
    unittest.main()
