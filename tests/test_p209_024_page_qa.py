"""A result page can be pressed and asked about, and the answer comes from that page.

The corner panel showed pages one after another and nothing else. Ahmed asked for the answers to be
interactive: a result you can press, and a question about the page in front. This suite holds both,
and the rule that keeps the second one honest - the question carries the page's own text and an
instruction to say when the page does not answer, rather than answering from the model's memory.
"""
from __future__ import annotations

import importlib.util
import unittest

from core import page_qa

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; page-qa-01 installs it")

_APP = None

PAGES = [{"title": "أحمد زويل", "text": "عالم كيمياء مصري حاصل على نوبل."},
         {"title": "pictures", "text": "صور"}]


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(['batman-tests'])
    return _APP


class PromptTests(unittest.TestCase):
    """The prompt and the ask, with no Qt involved."""

    def test_the_prompt_carries_the_page_and_the_rule(self):
        prompt = page_qa.build_prompt("امتى اتولد؟", {"title": "أحمد زويل", "text": "عالم كيمياء"})
        self.assertIn("أحمد زويل", prompt)
        self.assertIn("عالم كيمياء", prompt)
        self.assertIn("only the page", prompt)
        self.assertIn("امتى اتولد؟", prompt)

    def test_an_empty_question_is_refused(self):
        with self.assertRaises(page_qa.PageQuestionError):
            page_qa.build_prompt("   ", PAGES[0])

    def test_an_answer_comes_back(self):
        result = page_qa.ask(lambda prompt: "سنة ١٩٤٦", "امتى اتولد؟", PAGES[0])
        self.assertTrue(result["ok"])
        self.assertEqual(result["answer"], "سنة ١٩٤٦")

    def test_an_asker_that_fails_is_an_error_not_an_exception(self):
        def broken(_prompt):
            raise RuntimeError("no model is running")

        result = page_qa.ask(broken, "سؤال", PAGES[0])
        self.assertFalse(result["ok"])
        self.assertIn("no model", result["error"])

    def test_an_asker_that_answers_nothing_is_not_an_answer(self):
        result = page_qa.ask(lambda prompt: "   ", "سؤال", PAGES[0])
        self.assertFalse(result["ok"])
        self.assertIn("nothing", result["error"])

    def test_an_asker_that_took_the_question_is_pending_not_empty(self):
        result = page_qa.ask(lambda prompt: None, "سؤال", PAGES[0])
        self.assertTrue(result["ok"])
        self.assertTrue(result["pending"])

    def test_no_asker_at_all_is_refused(self):
        with self.assertRaises(page_qa.PageQuestionError):
            page_qa.ask(None, "سؤال", PAGES[0])


@NEEDS_QT
class PanelTests(unittest.TestCase):
    """The panel: a list you can press, and a question box that answers."""

    def panel(self, asker="default"):
        from gui.corner_companion import CornerCompanion

        qt_app()
        if asker == "default":
            asker = lambda prompt: "the page says 1946"
        return CornerCompanion(character="ALFRED", pages=PAGES, asker=asker)

    def test_the_pages_are_a_list_you_can_press(self):
        panel = self.panel()
        try:
            self.assertEqual(panel._index_list.count(), 2)
            self.assertEqual(panel.show_page(1), 1)
            self.assertEqual(panel.current_page().title, "pictures")
            self.assertEqual(panel.title_text(), "pictures")
        finally:
            panel.close()

    def test_asking_about_the_page_shows_the_answer(self):
        panel = self.panel()
        try:
            result = panel.ask_about_page("امتى اتولد؟")
            self.assertTrue(result["ok"])
            self.assertIn("1946", panel._answer.text())
        finally:
            panel.close()

    def test_with_no_model_the_ask_button_is_off_and_says_why(self):
        panel = self.panel(asker=None)
        try:
            self.assertFalse(panel._ask_button.isEnabled())
            self.assertTrue(panel._ask_button.toolTip())
        finally:
            panel.close()

    def test_an_answer_that_arrives_later_lands_in_the_panel(self):
        panel = self.panel(asker=lambda prompt: None)
        try:
            panel.ask_about_page("سؤال")
            panel.show_answer("وصل الرد")
            self.assertIn("وصل الرد", panel._answer.text())
        finally:
            panel.close()


if __name__ == "__main__":
    unittest.main()
