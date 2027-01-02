"""The avatar-check screen in Arabic: its own words, and the reasons it shows.

The reasons a file is refused come from `core.avatar_export` as English sentences. They now carry a
key and their values next to the sentence they always had, so the screen says them in the user's
language while the file's own facts - a mesh name, an accessor number - stay exactly as they are.
"""
from __future__ import annotations

import importlib.util
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HAS_QT = importlib.util.find_spec("PyQt6") is not None
NEEDS_QT = unittest.skipUnless(HAS_QT, "PyQt6 is not installed here; the screen workflows install it")

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_LATIN_WORD = re.compile(r"^[A-Za-z][A-Za-z'’]*$")
_NAMES = {"MAC", "UDP", "URL", "IP", "CLOUD", "AGENT", "OK", "JSON", "GLB", "VRM", "glTF"}
_VALUE_CHARS = re.compile(r"[0-9/:._@→←]")
_APP = None

TRIANGLE = ([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)], [(0, 1, 2)])


def qt_app():
    global _APP
    from PyQt6.QtWidgets import QApplication

    _APP = QApplication.instance() or _APP or QApplication(["batman-tests"])
    return _APP


def a_glb(document):
    """A GLB holding exactly this document, so one thing can be wrong in it on purpose."""
    import json
    import struct

    body = json.dumps(document).encode("utf-8")
    body += b" " * ((4 - len(body) % 4) % 4)
    chunks = struct.pack("<II", len(body), 0x4E4F534A) + body
    return struct.pack("<III", 0x46546C67, 2, 12 + len(chunks)) + chunks


def a_good_avatar():
    from core import avatar_export

    return avatar_export.export_glb(*TRIANGLE, name="mira", material="skin")


def english_sentences(text):
    """A whole English line, or three Latin words in a row inside an Arabic one."""
    words = []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'-")
        if word and _LATIN_WORD.match(word) and word not in _NAMES and not _VALUE_CHARS.search(word):
            words.append(word)
    if not words:
        return []
    if not _ARABIC.search(text or ""):
        return [" ".join(words)] if len(words) >= 2 else []
    run, found = [], []
    for token in re.split(r"\s+", text or ""):
        word = token.strip(".,:;!?؟،؛()[]«»\"'-")
        if word and _LATIN_WORD.match(word) and word not in _NAMES and not _VALUE_CHARS.search(word):
            run.append(word)
            continue
        if len(run) >= 3:
            found.append(" ".join(run))
        run = []
    if len(run) >= 3:
        found.append(" ".join(run))
    return found


def everything_shown(screen):
    from PyQt6.QtWidgets import QWidget

    texts = [screen.windowTitle()]
    for widget in screen.findChildren(QWidget):
        for text in (widget.accessibleName(), widget.accessibleDescription()):
            if text:
                texts.append(text)
        for getter in ("text", "placeholderText"):
            method = getattr(widget, getter, None)
            if callable(method):
                try:
                    value = method()
                except TypeError:
                    continue
                if isinstance(value, str) and value:
                    texts.append(value)
        if callable(getattr(widget, "document", None)):
            try:
                texts.append(widget.toPlainText())
            except Exception:                      # noqa: BLE001
                pass
    return texts


def a_screen(language):
    from gui.avatar_check_screen import AvatarCheckScreen

    qt_app()
    patcher = patch("core.i18n.current", lambda: language)
    patcher.start()
    return AvatarCheckScreen(), patcher


def a_file(folder, data):
    path = Path(folder) / "avatar.glb"
    path.write_bytes(data)
    return path


@NEEDS_QT
class TheAvatarCheckScreenSpeaksArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []
        self.screen, patcher = a_screen("ar")
        self._kept.append(self.screen)
        self.addCleanup(patcher.stop)

    def test_the_title_is_arabic(self):
        self.assertTrue(_ARABIC.search(self.screen.windowTitle()), self.screen.windowTitle())

    def test_the_buttons_are_arabic(self):
        from PyQt6.QtWidgets import QPushButton

        words = [button.text() for button in self.screen.findChildren(QPushButton)]
        self.assertTrue(words)
        for word in words:
            self.assertTrue(_ARABIC.search(word), f"this button is not Arabic: {word!r}")

    def test_every_accessible_name_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleName() for widget in self.screen.findChildren(QWidget)
                   if widget.accessibleName() and not _ARABIC.search(widget.accessibleName())]
        self.assertEqual(missing, [])

    def test_every_accessible_description_is_arabic(self):
        from PyQt6.QtWidgets import QWidget

        missing = [widget.accessibleDescription() for widget in self.screen.findChildren(QWidget)
                   if widget.accessibleDescription() and not _ARABIC.search(widget.accessibleDescription())]
        self.assertEqual(missing, [])

    def test_the_screen_runs_right_to_left(self):
        from PyQt6.QtCore import Qt

        self.assertEqual(self.screen.layoutDirection(), Qt.LayoutDirection.RightToLeft)


@NEEDS_QT
class TheThreeAnswersAreArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []
        self.screen, patcher = a_screen("ar")
        self._kept.append(self.screen)
        self.addCleanup(patcher.stop)

    def test_a_good_file_says_nothing_is_wrong_in_arabic(self):
        with tempfile.TemporaryDirectory() as folder:
            self.screen.check(a_file(folder, a_good_avatar()))
        self.assertTrue(_ARABIC.search(self.screen.verdict()), self.screen.verdict())
        self.assertNotIn("nothing is wrong with it", self.screen.verdict())

    def test_a_broken_file_names_what_is_wrong_in_arabic(self):
        with tempfile.TemporaryDirectory() as folder:
            self.screen.check(a_file(folder, b"too short"))
        self.assertTrue(_ARABIC.search(self.screen.verdict()), self.screen.verdict())
        self.assertTrue(_ARABIC.search(self.screen.detail()), self.screen.detail())

    def test_a_file_it_cannot_read_says_so_in_arabic(self):
        with tempfile.TemporaryDirectory() as folder:
            self.screen.check(Path(folder) / "missing.glb")
        self.assertTrue(_ARABIC.search(self.screen.verdict()), self.screen.verdict())


@NEEDS_QT
class NoEnglishSentenceSurvivesInArabic(unittest.TestCase):
    def setUp(self):
        self._kept = []

    def screen(self):
        screen, patcher = a_screen("ar")
        self.addCleanup(patcher.stop)
        self._kept.append(screen)
        return screen

    def assert_no_english(self, screen):
        offenders = []
        for text in everything_shown(screen):
            offenders.extend(english_sentences(text))
        self.assertEqual(offenders, [], f"English inside an Arabic screen: {offenders}")

    def test_the_screen_as_it_opens(self):
        self.assert_no_english(self.screen())

    def test_after_a_broken_file(self):
        screen = self.screen()
        with tempfile.TemporaryDirectory() as folder:
            screen.check(a_file(folder, b"too short"))
        self.assert_no_english(screen)

    def test_after_a_good_file(self):
        screen = self.screen()
        with tempfile.TemporaryDirectory() as folder:
            screen.check(a_file(folder, a_good_avatar()))
        self.assert_no_english(screen)


class TheReasonsCarryKeys(unittest.TestCase):
    def test_the_plain_list_of_sentences_is_unchanged(self):
        from core import avatar_export

        self.assertEqual(avatar_export.check_avatar(b"too short"),
                         ["that file is too short to be a GLB"])

    def test_the_same_reason_arrives_with_its_key(self):
        from core import avatar_export

        detailed = avatar_export.check_avatar_detailed(b"too short")
        self.assertEqual(detailed[0]["key"], "avatar.err_too_short")
        self.assertEqual(detailed[0]["text"], "that file is too short to be a GLB")

    def test_a_mesh_problem_carries_the_mesh_name(self):
        from core import avatar_export

        broken = a_glb({"asset": {"version": "2.0"}, "scenes": [{"nodes": []}],
                        "meshes": [{"name": "mira", "primitives": [{"attributes": {}}]}]})
        detailed = avatar_export.check_avatar_detailed(broken)
        keys = [item["key"] for item in detailed]
        self.assertIn("avatar.mesh_no_positions", keys)
        item = detailed[keys.index("avatar.mesh_no_positions")]
        self.assertEqual(item["values"], {"mesh": "mira"})


@NEEDS_QT
class TheListFitsWhatIsInIt(unittest.TestCase):
    """The list is as tall as its own content, the way the log-check screen's list is."""

    def setUp(self):
        self._kept = []

    def screen(self):
        screen, patcher = a_screen("ar")
        self.addCleanup(patcher.stop)
        self.addCleanup(screen.close)
        self._kept.append(screen)
        screen.show()
        from PyQt6.QtWidgets import QApplication

        QApplication.processEvents()
        return screen

    def test_one_problem_leaves_the_smallest_box(self):
        from PyQt6.QtWidgets import QApplication

        screen = self.screen()
        with tempfile.TemporaryDirectory() as folder:
            screen.check(a_file(folder, b"too short"))
        QApplication.processEvents()
        self.assertEqual(screen._detail.height(), screen.MIN_DETAIL)

    def test_many_problems_get_more_room(self):
        from PyQt6.QtWidgets import QApplication

        screen = self.screen()
        meshes = [{"name": f"mesh{number}", "primitives": [{"attributes": {}}]}
                  for number in range(20)]
        document = {"asset": {"version": "2.0"}, "scenes": [{"nodes": []}], "meshes": meshes}
        with tempfile.TemporaryDirectory() as folder:
            screen.check(a_file(folder, a_glb(document)))
        QApplication.processEvents()
        self.assertGreater(screen._detail.height(), 150)
        self.assertLessEqual(screen._detail.height(), screen.MAX_DETAIL)


@NEEDS_QT
class TheEnglishAvatarScreenIsUnchanged(unittest.TestCase):
    def test_the_english_words_are_the_ones_it_had(self):
        screen, patcher = a_screen("en")
        self._kept = [screen]
        self.addCleanup(patcher.stop)
        self.assertEqual(screen.windowTitle(), "CHECK AN AVATAR FILE")
        self.assertEqual(screen._choose.text(), "CHOOSE AN AVATAR FILE...")
        self.assertEqual(screen._verdict.accessibleName(), "Whether the avatar file is usable")
        with tempfile.TemporaryDirectory() as folder:
            screen.check(a_file(folder, b"too short"))
        self.assertTrue(screen.verdict().endswith("do not build on it until they are answered."),
                        screen.verdict())
        self.assertEqual(screen.detail(), "- that file is too short to be a GLB")


if __name__ == "__main__":
    unittest.main()
