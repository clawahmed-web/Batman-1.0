"""Security Center: an audit log that names the actor and the executor, and holds.

The matrix asks for an audit log showing who asked for an operation and who carried
it out. A log that can be edited afterwards proves nothing, so the entries form a hash
chain and this test tries to break it.

The rules:

- an entry with no actor, executor, action or outcome is refused, not written blank;
- each entry carries the hash of the line before it and of itself;
- a changed line, a removed line, a reordered pair and a blanked field are each
  caught, and the check names the line it broke at instead of answering yes or no;
- rotating moves the finished log into old/ and starts a new one whose first entry
  says where it came from; a log that does not hold together is not rotated;
- nothing is deleted.
"""
import json
import tempfile
import unittest
from pathlib import Path

from core import audit_log


class AuditLogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "audit-log.jsonl"

    def append(self, **kwargs):
        values = {"actor": "ahmed", "executor": "installer", "action": "install", "outcome": "done"}
        values.update(kwargs)
        return audit_log.append(self.path, **values)

    def lines(self):
        return [line for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def rewrite(self, lines):
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_every_entry_names_the_actor_and_the_executor(self):
        entry = self.append(target="C:/batman", details={"files": 279})
        self.assertEqual(entry["actor"], "ahmed")
        self.assertEqual(entry["executor"], "installer")
        self.assertEqual(entry["previous"], audit_log.GENESIS)
        self.assertEqual(len(entry["hash"]), 64)

    def test_a_blank_field_is_refused(self):
        for field in ("actor", "executor", "action", "outcome"):
            with self.subTest(field=field):
                with self.assertRaises(audit_log.AuditError) as raised:
                    self.append(**{field: "  "})
                self.assertIn(field, str(raised.exception))
        self.assertFalse(self.path.exists())

    def test_a_fresh_chain_verifies(self):
        for index in range(3):
            self.append(action=f"step-{index}")
        check = audit_log.verify(self.path)
        self.assertTrue(check["ok"], check)
        self.assertEqual(check["entries"], 3)
        self.assertIsNone(check["broken_at"])

    def test_a_changed_entry_is_caught_at_its_line(self):
        self.append(action="one")
        self.append(action="two")
        self.append(action="three")
        lines = self.lines()
        entry = json.loads(lines[1])
        entry["outcome"] = "refused"
        lines[1] = json.dumps(entry, ensure_ascii=False, sort_keys=True)
        self.rewrite(lines)
        check = audit_log.verify(self.path)
        self.assertFalse(check["ok"])
        self.assertEqual(check["broken_at"], 2)
        self.assertIn("own hash", check["reason"])

    def test_a_removed_entry_is_caught(self):
        for index in range(3):
            self.append(action=f"step-{index}")
        lines = self.lines()
        del lines[1]
        self.rewrite(lines)
        check = audit_log.verify(self.path)
        self.assertFalse(check["ok"])
        self.assertEqual(check["broken_at"], 2)
        self.assertIn("previous hash", check["reason"])

    def test_reordered_entries_are_caught(self):
        self.append(action="one")
        self.append(action="two")
        lines = self.lines()
        self.rewrite([lines[1], lines[0]])
        check = audit_log.verify(self.path)
        self.assertFalse(check["ok"])
        self.assertEqual(check["broken_at"], 1)

    def test_a_blanked_field_is_caught_even_if_the_hashes_were_recomputed(self):
        self.append(action="one")
        entry = json.loads(self.lines()[0])
        entry["actor"] = ""
        entry["hash"] = audit_log._digest(entry)
        self.rewrite([json.dumps(entry, ensure_ascii=False, sort_keys=True)])
        check = audit_log.verify(self.path)
        self.assertFalse(check["ok"])
        self.assertIn("no actor", check["reason"])

    def test_a_log_that_does_not_hold_together_is_not_rotated(self):
        self.append(action="one")
        lines = self.lines()
        entry = json.loads(lines[0])
        entry["outcome"] = "changed"
        self.rewrite([json.dumps(entry, ensure_ascii=False, sort_keys=True)])
        with self.assertRaises(audit_log.AuditError):
            audit_log.rotate(self.path)
        self.assertTrue(self.path.is_file())

    def test_rotation_keeps_the_old_file_and_says_where_it_came_from(self):
        self.append(action="one")
        self.append(action="two")
        result = audit_log.rotate(self.path, reason="size")
        self.assertTrue(result["rotated"])
        kept = Path(result["kept"])
        self.assertTrue(kept.is_file())
        self.assertIn("old", kept.parts)
        self.assertEqual(len(kept.read_text(encoding="utf-8").splitlines()), 2)
        first = audit_log.read(self.path)[0]
        self.assertEqual(first["action"], "log-rotated")
        self.assertEqual(first["details"]["reason"], "size")
        self.assertEqual(first["previous"], audit_log.GENESIS)

    def test_rotating_an_empty_log_says_so_and_writes_nothing(self):
        result = audit_log.rotate(self.path)
        self.assertFalse(result["rotated"])
        self.assertFalse(self.path.exists())


try:
    from PyQt6.QtWidgets import QApplication
except Exception:  # pragma: no cover - Qt is not installed here
    QApplication = None


@unittest.skipIf(QApplication is None, "PyQt6 is not installed")
class WindowWritesTheAuditLogTests(unittest.TestCase):
    """The installer window is one of the executors, and it says so in the log."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(['batman-tests'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.payload = self.base / "payload"
        (self.payload / "app").mkdir(parents=True)
        (self.payload / "app" / "main.py").write_text("print('batman')\n", encoding="utf-8", newline="\n")
        self.target = self.base / "installed"
        from gui import installer_window
        self.window_module = installer_window

    def make(self, **kwargs):
        return self.window_module.InstallerWindow(self.payload, self.target, **kwargs)

    def test_an_install_is_recorded_with_its_actor_and_executor(self):
        window = self.make()
        self.assertTrue(window.install()["ok"], window._status.text())
        entries = audit_log.read(self.target / audit_log.LOG_NAME)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["actor"], "user")
        self.assertEqual(entries[0]["executor"], "installer-window")
        self.assertEqual(entries[0]["action"], "install")
        self.assertEqual(entries[0]["outcome"], "done")
        self.assertTrue(audit_log.verify(self.target / audit_log.LOG_NAME)["ok"])

    def test_a_refused_install_is_recorded_as_refused(self):
        window = self.make()
        window.install()
        (self.payload / "app" / "main.py").write_text("print('v2')\n", encoding="utf-8")
        second = self.make(version="2.0")
        self.assertFalse(second.install()["ok"])
        entries = audit_log.read(self.target / audit_log.LOG_NAME)
        refused = [entry for entry in entries if entry["outcome"] == "refused"]
        self.assertEqual(len(refused), 1)
        self.assertEqual(refused[0]["action"], "install")
        self.assertEqual(refused[0]["details"]["installed"], "1.0")

    def test_backup_and_restore_are_recorded(self):
        window = self.make()
        window.install()
        window.back_up()
        (self.target / "app" / "main.py").unlink()
        window.restore_backup()
        actions = [entry["action"] for entry in audit_log.read(self.target / audit_log.LOG_NAME)]
        self.assertEqual(actions, ["install", "backup", "restore"])
        self.assertTrue(audit_log.verify(self.target / audit_log.LOG_NAME)["ok"])


if __name__ == "__main__":
    unittest.main()
