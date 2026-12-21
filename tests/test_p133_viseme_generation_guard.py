from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class VisemeGenerationGuardTests(unittest.TestCase):
    def read(self, *parts):
        return (ROOT.joinpath(*parts)).read_text(encoding="utf-8")

    def test_received_audio_chunks_are_tagged_with_the_active_generation(self):
        source = self.read("app", "main.py")
        self.assertIn("self.audio_in_queue.put_nowait(", source)
        self.assertIn("(generation, _audio_data[_i : _i + _SLICE])", source)
        self.assertIn("generation = self._playback_generation", source)

    def test_playback_rejects_stale_and_interrupted_chunks(self):
        source = self.read("app", "main.py")
        self.assertIn("generation, chunk = item", source)
        self.assertIn("self._interrupted or generation != self._playback_generation", source)
        self.assertIn("queued_generation, queued_chunk = queued_item", source)
        self.assertIn("pending_item = queued_item", source)

    def test_interrupt_advances_generation_before_draining_queue(self):
        source = self.read("app", "main.py")
        start = source.index("def interrupt(self) -> None:")
        end = source.index("def ", start + 5)
        interrupt = source[start:end]
        self.assertLess(interrupt.index("self._playback_generation += 1"), interrupt.index("q.get_nowait()"))
        self.assertIn("self.set_speaking(False)", interrupt)
        self.assertIn("self._visemes.reset()", interrupt)

    def test_normal_speech_stop_advances_generation_and_clears_ui(self):
        source = self.read("app", "main.py")
        start = source.index("def set_speaking(self, value: bool):")
        end = source.index("def set_push_to_talk", start)
        stop = source[start:end]
        self.assertIn("self._playback_generation += 1", stop)
        self.assertIn("clear_visemes(generation)", stop)

    def test_generation_is_forwarded_to_both_desktop_renderers(self):
        source = self.read("app", "gui", "window.py")
        self.assertIn("self.hud.push_visemes(frames, hop, at, generation)", source)
        self.assertIn("widget.push_visemes(frames, hop, at, generation)", source)
        self.assertIn("self.hud.clear_visemes(generation)", source)
        self.assertIn("widget.clear_visemes(generation)", source)

    def test_both_desktop_renderers_reject_older_generations_under_lock(self):
        for path in (("app", "gui", "hud.py"), ("app", "gui", "avatar_creator.py")):
            source = self.read(*path)
            self.assertIn("with self._viseme_lock:", source)
            self.assertIn("generation < self._viseme_generation", source)
            self.assertIn("self._viseme_generation = generation", source)

    def test_browser_preview_rejects_old_generation_before_scheduling(self):
        source = self.read("app", "dashboard", "static", "avatar_preview.html")
        self.assertIn('import { createBatmanVisemeGenerationGuard } from "./avatar_viseme_session.js";', source)
        self.assertIn("if (!visemeGeneration.accepts(generation)) return false;", source)
        self.assertIn("if (generation !== undefined && !visemeGeneration.set(generation)) return false;", source)

    def test_node_generation_guard_suite_is_in_integrated_workflow(self):
        workflow = self.read(".github", "workflows", "batman-p132-viseme-overlap-merge-guard.yml")
        self.assertIn("tests-js/avatar_viseme_session.test.mjs", workflow)
        self.assertIn("tests/test_p133_viseme_generation_guard.py", workflow)


if __name__ == "__main__":
    unittest.main()
