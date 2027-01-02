"""Round 4 of the Avatar Studio: camera views, the unsaved marker, copy and reset.

These are the parts of the round that live in Python rather than in the page.
The camera buttons only send a command to the studio page, so a fake view that
records the JavaScript is enough to prove each button asks for its own view.
The marker, the copy and the reset all write through the profile store, so the
store is the evidence.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


class AvatarStudioRound4Tests(unittest.TestCase):
    def setUp(self):
        try:
            from PyQt6.QtWidgets import QApplication
            from gui import avatar_creator
            from core.avatar_profiles import AvatarProfileStore
        except ImportError:
            self.skipTest("PyQt6 is not installed in this test environment")
        self.avatar_creator = avatar_creator
        self.store_class = AvatarProfileStore
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = QApplication.instance() or QApplication(['batman-tests'])

    def _dialog(self):
        avatar_creator = self.avatar_creator
        store = self.store_class(Path(self.temp.name))
        installer = Mock()
        installer.is_installed.return_value = False
        models = Mock()
        models.metadata.return_value = None
        server = Mock()
        profiles = (("Alfred", "alfred"), ("Jarvis", "jarvis"))
        patches = [
            patch.object(avatar_creator, "AvatarCreatorInstaller", return_value=installer),
            patch.object(avatar_creator, "AvatarModelStore", return_value=models),
            patch.object(avatar_creator, "AvatarCreatorServer", return_value=server),
            patch.object(avatar_creator, "AvatarProfileStore", return_value=store),
            patch.object(avatar_creator, "assistant_profile_options", return_value=profiles),
            patch.object(avatar_creator, "QWebEngineView", None),
            patch.object(avatar_creator.QMessageBox, "warning", lambda *a, **k: None),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        return avatar_creator.AvatarCreatorDialog(), store

    def _recording_view(self, dialog):
        class Recording:
            def __init__(self):
                self.calls = []
                self.page_holder = None

            def page(self):
                return self

            def runJavaScript(self, script):
                self.calls.append(script)

        view = Recording()
        dialog.view = view
        return view

    # --- camera views ---------------------------------------------------
    def test_each_camera_button_asks_for_its_own_view(self):
        dialog, _ = self._dialog()
        view = self._recording_view(dialog)
        expected = {
            "avatarViewFace": "face",
            "avatarViewUpper": "upper",
            "avatarViewFull": "full",
        }
        for object_name, target in expected.items():
            with self.subTest(button=object_name):
                view.calls.clear()
                dialog._focus_camera(Mock(objectName=lambda name=object_name: name))
                self.assertEqual(len(view.calls), 1)
                self.assertIn(f"view('{target}')", view.calls[0])

    def test_an_unknown_camera_button_falls_back_to_the_full_body(self):
        dialog, _ = self._dialog()
        view = self._recording_view(dialog)
        dialog._focus_camera(Mock(objectName=lambda: "somethingElse"))
        self.assertIn("view('full')", view.calls[0])

    def test_a_missing_view_does_not_raise(self):
        dialog, _ = self._dialog()
        dialog.view = None
        dialog._focus_camera(Mock(objectName=lambda: "avatarViewFace"))

    # --- the unsaved marker --------------------------------------------
    def test_changing_a_control_marks_the_profile_unsaved(self):
        dialog, _ = self._dialog()
        dialog._mark_clean("")
        self.assertEqual(dialog.profile_state.text(), "")
        dialog.body_shape.setCurrentIndex(0)
        dialog._mark_dirty()
        self.assertEqual(dialog.profile_state.text(), "UNSAVED")
        self.assertTrue(dialog._dirty)

    def test_a_refresh_does_not_look_like_an_edit(self):
        dialog, _ = self._dialog()
        dialog._mark_clean("")
        dialog._suppress_dirty = True
        try:
            dialog._mark_dirty()
        finally:
            dialog._suppress_dirty = False
        self.assertEqual(dialog.profile_state.text(), "")
        self.assertFalse(dialog._dirty)

    def test_a_save_clears_the_marker(self):
        dialog, _ = self._dialog()
        dialog._mark_dirty()
        dialog._mark_clean("SAVED")
        self.assertEqual(dialog.profile_state.text(), "SAVED")
        self.assertFalse(dialog._dirty)

    # --- copy -----------------------------------------------------------
    def test_copying_a_look_writes_the_target_and_leaves_the_source_alone(self):
        dialog, store = self._dialog()
        dialog.profile.setCurrentIndex(0)
        source = dialog._profile_id()
        dialog._mark_clean("")
        dialog.body_shape.setCurrentIndex(dialog.body_shape.count() - 1)
        dialog.hair_color.setText("#123456")
        dialog.height_scale.setValue(dialog.height_scale.value() + 5)
        before = store.load(source)
        target = next(
            dialog.copy_target.itemData(index)
            for index in range(dialog.copy_target.count())
        )
        dialog.copy_target.setCurrentIndex(0)
        dialog._copy_appearance()
        copied = store.load(target)
        self.assertEqual(copied.hair_color, "#123456")
        self.assertEqual(copied.body_shape, dialog.body_shape.currentData())
        self.assertAlmostEqual(copied.height_scale, dialog.height_scale.value())
        self.assertEqual(store.load(source), before)

    def test_the_copy_list_never_offers_the_profile_you_are_editing(self):
        dialog, _ = self._dialog()
        dialog.profile.setCurrentIndex(0)
        current = dialog._profile_id()
        offered = [dialog.copy_target.itemData(i) for i in range(dialog.copy_target.count())]
        self.assertNotIn(current, offered)

    # --- reset ----------------------------------------------------------
    def test_reset_returns_the_profile_to_its_defaults(self):
        dialog, store = self._dialog()
        dialog.profile.setCurrentIndex(0)
        profile_id = dialog._profile_id()
        dialog.hair_color.setText("#abcdef")
        store.save(self.avatar_creator.replace(store.load(profile_id), hair_color="#abcdef"))
        with patch.object(self.avatar_creator.QMessageBox, "question",
                          return_value=self.avatar_creator.QMessageBox.StandardButton.Yes):
            dialog._reset_appearance()
        self.assertNotEqual(store.load(profile_id).hair_color, "#abcdef")

    def test_reset_does_nothing_when_it_is_declined(self):
        dialog, store = self._dialog()
        dialog.profile.setCurrentIndex(0)
        profile_id = dialog._profile_id()
        store.save(self.avatar_creator.replace(store.load(profile_id), hair_color="#abcdef"))
        with patch.object(self.avatar_creator.QMessageBox, "question",
                          return_value=self.avatar_creator.QMessageBox.StandardButton.No):
            dialog._reset_appearance()
        self.assertEqual(store.load(profile_id).hair_color, "#abcdef")


if __name__ == "__main__":
    unittest.main()
