"""The memory panel has a search box, and the box is the real search - not a filter over text.

Ahmed's rule is that a module with no path in the interface does not count as done, so
core.universal_search needed a box to live in. This suite holds that box: every word has to be
there, the Arabic is matched the way it is written, a private record is never returned by an
ordinary search, and clearing the box brings every row back.

The decision itself lives in core.universal_search.visible_ids, so most of these tests run on a
machine with no Qt at all - the mistake that turned the drop-zone suite red was pure logic sitting
in a gui module.
"""
from __future__ import annotations

import importlib.util
import unittest
from unittest import mock

from core import universal_search

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; memory-search-01 installs it")

_APP = None


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


def record(source, ident, title, text=""):
    return {"source": source, "id": ident, "title": title, "text": text, "updated": "2026-12-31"}


class RuleTests(unittest.TestCase):
    """What a typed query keeps, with no Qt involved."""

    ROWS = [
        record("memory", "fact:city", "city — Alexandria", "lives in Alexandria"),
        record("memory", "fact:drink", "drink — tea", "likes tea in the morning"),
        record("session", "session:0", "2026-12-30 — a long talk about the site", "the site rebuild"),
    ]

    def test_an_empty_box_keeps_every_row_and_says_nothing(self):
        result = universal_search.visible_ids(self.ROWS, "")
        self.assertEqual(result["ids"], [row["id"] for row in self.ROWS])
        self.assertEqual(result["note"], "")

    def test_only_the_rows_with_the_word_stay(self):
        result = universal_search.visible_ids(self.ROWS, "tea")
        self.assertEqual(result["ids"], ["fact:drink"])
        self.assertIn("1", result["note"])

    def test_every_word_has_to_be_there(self):
        self.assertEqual(universal_search.visible_ids(self.ROWS, "tea alexandria")["ids"], [])

    def test_the_arabic_is_matched_without_its_marks(self):
        rows = [record("memory", "fact:country", "country — مصر", "بيعيش في مصر")]
        self.assertEqual(universal_search.visible_ids(rows, "مِصر")["ids"], ["fact:country"])

    def test_a_session_summary_is_found_by_a_word_in_it(self):
        self.assertEqual(universal_search.visible_ids(self.ROWS, "rebuild")["ids"], ["session:0"])

    def test_a_private_record_never_comes_back_from_an_ordinary_search(self):
        rows = self.ROWS + [dict(record("explicit", "session:9", "a private session", "secret"),
                                 private=True)]
        result = universal_search.visible_ids(rows, "secret")
        self.assertEqual(result["ids"], [])
        self.assertEqual(result["kept_out"], 1)
        self.assertNotIn("secret", result["note"])

    def test_a_box_with_no_words_in_it_is_refused_rather_than_answered_with_everything(self):
        result = universal_search.visible_ids(self.ROWS, "!!!")
        self.assertEqual(result["ids"], [])
        self.assertTrue(result["error"])

    def test_finding_nothing_is_said_plainly(self):
        result = universal_search.visible_ids(self.ROWS, "زebra")
        self.assertEqual(result["ids"], [])
        self.assertIn("مفيش", result["note"])


@NEEDS_QT
class PanelTests(unittest.TestCase):
    """The box is on the panel, and typing into it really hides the rows that do not match."""

    @staticmethod
    def fact(key, value, **extra):
        row = {"category": "preference", "key": key, "value": value, "updated": "2026-12-31",
               "fingerprint": "{}"}
        row.update(extra)
        return row

    def panel(self, facts):
        from gui.overlays import MemoryOverlay

        qt_app()
        snapshot = {"facts": list(facts), "sessions": [],
                    "path": __import__("pathlib").Path("/tmp/does-not-matter/memory.json")}
        with mock.patch("memory.memory_manager.memory_review_snapshot", lambda profile_id: snapshot), \
             mock.patch("core.runtime_identity.runtime_profile",
                        lambda: type("P", (), {"id": "alfred", "display_name": "Alfred"})()):
            return MemoryOverlay()

    def rows_of(self, panel):
        return {rid: holder for rid, holder, _record in panel._search_rows}

    def test_the_panel_has_a_search_box(self):
        from PyQt6.QtWidgets import QLineEdit

        panel = self.panel([self.fact("drink", "tea")])
        boxes = [box for box in panel.findChildren(QLineEdit)
                 if box.accessibleName() == "Search saved memory"]
        self.assertEqual(len(boxes), 1)
        panel.close()

    def test_typing_a_word_hides_the_rows_without_it(self):
        panel = self.panel([self.fact("drink", "tea"), self.fact("city", "Alexandria")])
        box = next(child for child in panel.findChildren(__import__(
            "PyQt6.QtWidgets", fromlist=["QLineEdit"]).QLineEdit)
            if child.accessibleName() == "Search saved memory")
        box.setText("tea")
        rows = self.rows_of(panel)
        self.assertFalse(rows["fact:drink"].isHidden())
        self.assertTrue(rows["fact:city"].isHidden())
        self.assertIn("1", panel._search_status.text())
        panel.close()

    def test_clearing_the_box_brings_every_row_back(self):
        panel = self.panel([self.fact("drink", "tea"), self.fact("city", "Alexandria")])
        from PyQt6.QtWidgets import QLineEdit

        box = next(child for child in panel.findChildren(QLineEdit)
                   if child.accessibleName() == "Search saved memory")
        box.setText("tea")
        box.setText("")
        rows = self.rows_of(panel)
        self.assertFalse(rows["fact:drink"].isHidden())
        self.assertFalse(rows["fact:city"].isHidden())
        self.assertFalse(panel._search_status.isVisible())
        panel.close()

    def test_a_private_fact_is_not_found_by_searching_for_it(self):
        panel = self.panel([self.fact("drink", "tea"),
                            self.fact("a very private detail", "secret", mode="private")])
        from PyQt6.QtWidgets import QLineEdit

        box = next(child for child in panel.findChildren(QLineEdit)
                   if child.accessibleName() == "Search saved memory")
        box.setText("secret")
        self.assertNotIn("fact:a very private detail", self.rows_of(panel))
        panel.close()


if __name__ == "__main__":
    unittest.main()
