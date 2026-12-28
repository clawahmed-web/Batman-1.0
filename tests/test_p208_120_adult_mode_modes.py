"""P208.120: four modes, and a nine-step arc that cannot be skipped."""
import unittest

from core import adult_mode_modes as modes


class ModeTests(unittest.TestCase):
    def test_there_are_four_modes(self):
        self.assertEqual(len(modes.modes()), 4)
        self.assertEqual(set(item["id"] for item in modes.modes()),
                         {"interactive", "novel", "roleplay", "director"})

    def test_an_unknown_mode_is_refused(self):
        with self.assertRaises(modes.ModeError):
            modes.Mode(id="sandbox")

    def test_each_mode_has_an_arabic_and_an_english_name(self):
        for item in modes.modes():
            self.assertTrue(item["name"])
            self.assertTrue(item["name_ar"])

    def test_roleplay_waits_for_the_user_and_novel_does_not(self):
        self.assertTrue(modes.Mode(id="roleplay").waits_for_user)
        self.assertFalse(modes.Mode(id="novel").waits_for_user)

    def test_the_novel_is_narrated_and_roleplay_is_spoken(self):
        self.assertEqual(modes.Mode(id="novel").speaker, "narrator")
        self.assertEqual(modes.Mode(id="roleplay").speaker, "character")

    def test_a_reply_longer_than_the_mode_allows_is_refused(self):
        mode = modes.Mode(id="roleplay")
        with self.assertRaises(modes.ModeError):
            mode.check_reply("x" * (mode.max_reply_chars + 1))

    def test_an_empty_reply_is_refused(self):
        with self.assertRaises(modes.ModeError):
            modes.Mode(id="interactive").check_reply("  ")

    def test_a_reply_inside_the_limit_is_kept(self):
        self.assertEqual(modes.Mode(id="interactive").check_reply("hello"), "hello")

    def test_the_arc_has_nine_steps_in_order(self):
        ids = modes.step_ids()
        self.assertEqual(len(ids), 9)
        self.assertEqual(ids[0], "hook")
        self.assertEqual(ids[-1], "epilogue")

    def test_the_arc_starts_at_the_hook(self):
        self.assertEqual(modes.next_step(None)["id"], "hook")

    def test_each_step_leads_to_the_next(self):
        self.assertEqual(modes.next_step("hook")["id"], "meet")
        self.assertEqual(modes.next_step("climax")["id"], "resolution")

    def test_the_arc_ends_after_the_epilogue(self):
        self.assertIsNone(modes.next_step("epilogue"))

    def test_a_step_cannot_be_skipped(self):
        with self.assertRaises(modes.ModeError):
            modes.advance("hook", "climax")

    def test_the_next_step_is_taken_when_asked_for(self):
        self.assertEqual(modes.advance("hook", "meet")["id"], "meet")

    def test_an_unknown_step_is_refused(self):
        with self.assertRaises(modes.ModeError):
            modes.next_step("interlude")

    def test_nothing_advances_past_the_end(self):
        with self.assertRaises(modes.ModeError):
            modes.advance("epilogue", "epilogue")


if __name__ == "__main__":
    unittest.main()
