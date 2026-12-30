"""P208.110: the studio — body parts, outfits, poses, scenes, and the empty slots.

The mode's characters exist with a fixed adult identity. This is what a scene is made
of, and what has to be true before any of it can be used:

- nothing opens while the mode is off, and off is where it starts;
- a part of the body comes from a fixed list, and a value on it is a number 0..100 or a
  short string - never free text that quietly becomes content;
- an outfit's layers come off one at a time and the others are untouched;
- a pose adjusts named values and refuses a part that does not exist;
- a scene refuses a pose set for someone who is not in it;
- the slots start empty, stay empty until the person writes them, and the studio reports
  how many are left;
- a studio saves and loads per character and never touches another character's file;
- nothing is sent to a model while the slots are empty, and a backend is only used when
  it is the one wired for this mode.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import adult_mode, adult_mode_provider as provider, adult_mode_studio as studio

PASSWORD = "correct horse battery"


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch("core.paths.config_dir", return_value=self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def open_mode(self):
        if not adult_mode.available():
            self.skipTest("argon2-cffi is not installed")
        adult_mode.activate(PASSWORD, confirm_adult=True)

    def make(self, character="mira"):
        return studio.Studio(profile_id="profile-1", character_id=character)


class GateTests(Base):
    def test_the_studio_is_shut_while_the_mode_is_off(self):
        self.assertFalse(studio.gate_status()["open"])
        with self.assertRaises(studio.StudioLocked):
            studio.load("profile-1", "mira")
        with self.assertRaises(studio.StudioLocked):
            studio.save(self.make())

    def test_the_studio_opens_only_after_the_mode_is_activated_with_the_age_confirmation(self):
        if not adult_mode.available():
            self.skipTest("argon2-cffi is not installed")
        with self.assertRaises(adult_mode.AdultModeError):
            adult_mode.activate(PASSWORD, confirm_adult=False)
        self.assertFalse(studio.gate_status()["open"])
        self.open_mode()
        self.assertTrue(studio.gate_status()["open"])
        self.assertTrue(studio.gate_status()["age_attested"])

    def test_locking_the_mode_shuts_the_studio_again(self):
        self.open_mode()
        studio.save(self.make())
        adult_mode.lock()
        self.assertFalse(studio.gate_status()["open"])
        with self.assertRaises(studio.StudioLocked):
            studio.load("profile-1", "mira")


class BodyTests(Base):
    def test_a_value_is_a_number_from_zero_to_a_hundred(self):
        body = studio.Body().set("chest", "size", 40)
        self.assertEqual(body.get("chest", "size"), 40)
        with self.assertRaises(studio.StudioError):
            body.set("chest", "size", 140)

    def test_a_string_value_stays_short_so_it_cannot_become_content(self):
        body = studio.Body().set("hair", "detail", "long")
        self.assertEqual(body.get("hair", "detail"), "long")
        with self.assertRaises(studio.StudioError):
            body.set("hair", "detail", "x" * 300)

    def test_a_part_that_is_not_on_the_list_is_refused(self):
        with self.assertRaises(studio.StudioError):
            studio.Body().set("tail", "size", 10)

    def test_an_attribute_that_is_not_recorded_is_refused(self):
        with self.assertRaises(studio.StudioError):
            studio.Body().set("face", "backstory", 10)

    def test_a_true_or_false_is_not_a_value(self):
        with self.assertRaises(studio.StudioError):
            studio.Body().set("face", "shape", True)


class OutfitTests(Base):
    def outfit(self):
        return studio.Outfit(id="day", name="day clothes", layers=[
            studio.Layer("shirt", "shirt", covers=("chest", "shoulders")),
            studio.Layer("trousers", "trousers", covers=("hips", "legs")),
        ])

    def test_layers_start_worn_and_come_off_one_at_a_time(self):
        outfit = self.outfit()
        self.assertEqual(outfit.worn(), ["shirt", "trousers"])
        outfit.undress("shirt")
        self.assertEqual(outfit.worn(), ["trousers"])
        self.assertEqual(outfit.removed(), ["shirt"])

    def test_putting_a_layer_back_is_its_own_act(self):
        outfit = self.outfit().undress("shirt")
        self.assertEqual(outfit.removed(), ["shirt"])
        outfit.dress("shirt")
        self.assertEqual(outfit.worn(), ["shirt", "trousers"])

    def test_a_layer_that_does_not_exist_is_refused(self):
        with self.assertRaises(studio.StudioError):
            self.outfit().undress("hat")

    def test_what_is_not_covered_is_worked_out_from_what_is_worn(self):
        outfit = self.outfit().undress("trousers")
        self.assertIn("legs", outfit.uncovered())
        self.assertNotIn("chest", outfit.uncovered())


class PoseAndSceneTests(Base):
    def test_a_pose_adjusts_named_values_on_the_body(self):
        pose = studio.Pose("sit", "sitting", adjustments={"legs": {"shape": 30}})
        body = pose.apply(studio.Body())
        self.assertEqual(body.get("legs", "shape"), 30)

    def test_a_pose_that_names_a_part_that_does_not_exist_is_refused(self):
        with self.assertRaises(studio.StudioError):
            studio.Pose("sit", "sitting", adjustments={"tail": {"shape": 30}})

    def test_a_scene_refuses_a_pose_for_someone_who_is_not_in_it(self):
        with self.assertRaises(studio.StudioError) as caught:
            studio.Scene("s1", "the room", "home", participants=["mira"], poses={"omar": "sit"})
        self.assertIn("not in this scene", str(caught.exception))

    def test_a_scene_needs_someone_in_it_and_a_place(self):
        with self.assertRaises(studio.StudioError):
            studio.Scene("s1", "the room", "home", participants=[])
        with self.assertRaises(studio.StudioError):
            studio.Scene("s1", "the room", "  ", participants=["mira"])


class SlotTests(Base):
    def test_every_slot_starts_empty_and_the_studio_says_how_many_are_left(self):
        made = self.make()
        self.assertEqual(made.filled_slots(), {})
        self.assertEqual(made.empty_slots(), list(studio.SLOT_TEMPLATE))
        self.assertFalse(made.progress()["ready"])

    def test_the_person_fills_a_slot_and_the_progress_moves(self):
        made = self.make().set_slot("scene.prompt", "what he wrote")
        self.assertEqual(made.filled_slots(), {"scene.prompt": "what he wrote"})
        self.assertNotIn("scene.prompt", made.empty_slots())
        self.assertTrue(made.progress()["ready"])

    def test_each_outfit_pose_and_scene_gets_its_own_slot(self):
        made = self.make()
        made.outfits.append(studio.Outfit("day", "day clothes", []))
        made.poses.append(studio.Pose("sit", "sitting"))
        made.scenes.append(studio.Scene("s1", "the room", "home", ["mira"]))
        self.assertIn("outfit.day.notes", made.slot_names())
        self.assertIn("pose.sit.notes", made.slot_names())
        self.assertIn("scene.s1.notes", made.slot_names())


class StorageTests(Base):
    def test_a_studio_saves_and_loads_per_character(self):
        self.open_mode()
        made = self.make()
        made.body.set("hair", "shape", 20)
        made.set_slot("scene.prompt", "his words")
        path = studio.save(made)
        self.assertTrue(path.is_file())
        back = studio.load("profile-1", "mira")
        self.assertEqual(back.body.get("hair", "shape"), 20)
        self.assertEqual(back.slot("scene.prompt"), "his words")

    def test_saving_one_character_leaves_the_other_alone(self):
        self.open_mode()
        studio.save(self.make("mira").set_slot("body.notes", "mira's"))
        studio.save(self.make("omar").set_slot("body.notes", "omar's"))
        self.assertEqual(studio.characters_with_studio("profile-1"), ["mira", "omar"])
        self.assertEqual(studio.load("profile-1", "mira").slot("body.notes"), "mira's")

    def test_a_character_with_no_studio_says_so(self):
        self.open_mode()
        with self.assertRaises(studio.StudioError) as caught:
            studio.load("profile-1", "nobody")
        self.assertIn("no studio yet", str(caught.exception))

    def test_the_studio_lives_under_the_modes_own_root(self):
        self.open_mode()
        path = studio.save(self.make())
        self.assertTrue(str(path).startswith(str(self.root / "explicit" / "studio")))

    def test_a_path_built_from_a_sneaky_id_is_refused(self):
        with self.assertRaises(studio.StudioError):
            studio.store_path("profile-1", "../../etc/passwd")


class WiringTests(Base):
    def test_nothing_is_sent_while_every_slot_is_empty(self):
        self.open_mode()
        with self.assertRaises(studio.StudioError) as caught:
            studio.compose(self.make())
        self.assertIn("nothing to send", str(caught.exception))

    def test_the_request_carries_the_identity_and_only_what_the_person_filled(self):
        self.open_mode()
        made = self.make().set_slot("scene.prompt", "his words")
        request = studio.request_for(made, session_id="session-1")
        self.assertIn("character: mira", request.text)
        self.assertIn("his words", request.text)
        self.assertNotIn("body.notes", request.text)

    def test_the_backend_wired_for_this_mode_is_the_one_used(self):
        self.open_mode()
        fake = provider.FakeBackend(replies=("ok",))
        chosen = studio.StudioBackend(provider.ProviderDescriptor("fake", True, False), fake,
                                     explicit=True)
        other = studio.StudioBackend(provider.ProviderDescriptor("plain", True, False),
                                     provider.FakeBackend(), explicit=False)
        made = self.make().set_slot("scene.prompt", "his words")
        result = studio.send(made, [other, chosen], session_id="session-1")
        self.assertTrue(result.ok)
        self.assertEqual(len(fake.requests), 1)

    def test_with_no_backend_wired_for_the_mode_nothing_is_sent(self):
        self.open_mode()
        other = studio.StudioBackend(provider.ProviderDescriptor("plain", True, False),
                                     provider.FakeBackend(), explicit=False)
        made = self.make().set_slot("scene.prompt", "his words")
        with self.assertRaises(studio.StudioError) as caught:
            studio.send(made, [other], session_id="session-1")
        self.assertIn("no backend is wired", str(caught.exception))

    def test_a_cloud_backend_still_needs_recorded_consent(self):
        self.open_mode()
        cloud = studio.StudioBackend(
            provider.ProviderDescriptor("cloud", local=False, requires_download=False),
            provider.FakeBackend(), explicit=True)
        made = self.make().set_slot("scene.prompt", "his words")
        with self.assertRaises(provider.CloudConsentRequired):
            studio.send(made, [cloud], session_id="session-1")


if __name__ == "__main__":
    unittest.main()
