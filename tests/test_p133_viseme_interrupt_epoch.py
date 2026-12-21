from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class VisemeInterruptEpochTests(unittest.TestCase):
    def test_receive_loop_tags_each_audio_chunk_with_current_generation(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("self._playback_generation_lock = threading.Lock()", source)
        self.assertIn("generation = self._playback_generation", source)
        self.assertIn("(generation, _audio_data[_i : _i + _SLICE])", source)

    def test_playback_loop_rejects_stale_generation_before_viseme_dispatch(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("generation, chunk = item", source)
        self.assertIn("generation != self._playback_generation", source)
        self.assertIn("interrupted_turn = self._interrupted", source)
        self.assertIn("self.ui.push_visemes(frames, hop, at, generation)", source)

    def test_normal_completion_rechecks_queue_and_turn_event_under_generation_lock(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("except asyncio.TimeoutError:", source.index("async def _play_audio"))
        end = source.index("generation, chunk = item", start)
        timeout = source[start:end]
        self.assertIn("with self._playback_generation_lock:", timeout)
        self.assertIn("self.audio_in_queue.empty()", timeout)
        self.assertIn("self._turn_done_event.clear()", timeout)
        self.assertIn("generation_advanced=True", timeout)
        self.assertLess(timeout.index("self._turn_done_event.clear()"), timeout.index("self.set_speaking("))

    def test_playback_batch_never_mixes_generations(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn("queued_generation, queued_chunk = queued_item", source)
        self.assertIn("if queued_generation != generation:", source)
        self.assertIn("pending_item = queued_item", source)
        self.assertIn("batch.extend(queued_chunk)", source)

    def test_window_clears_both_classic_and_full_body_viseme_schedules(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("self.hud.clear_visemes(generation)", source)
        self.assertIn("widget.clear_visemes(generation)", source)

    def test_interrupt_invalidates_generation_before_draining_queue(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("def interrupt(self) -> None:")
        end = source.index("def speak(self, text: str):", start)
        interrupt = source[start:end]
        self.assertIn("self._interrupted = True", interrupt)
        self.assertIn("self._playback_generation += 1", interrupt)
        self.assertLess(interrupt.index("self._playback_generation += 1"), interrupt.index("q.get_nowait()"))

    def test_normal_speech_stop_advances_generation_and_clears_ui(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("def set_speaking(self, value: bool):")
        end = source.index("def set_push_to_talk", start)
        stop = source[start:end]
        self.assertIn("self._playback_generation += 1", stop)
        self.assertIn("clear_visemes(generation)", stop)

    def test_main_window_routes_generation_to_full_body_widget(self):
        source = (ROOT / "app" / "gui" / "window.py").read_text(encoding="utf-8")
        self.assertIn("def push_visemes(self, frames, hop: float, at: float, generation=None)", source)
        self.assertIn("widget.push_visemes(frames, hop, at, generation)", source)
        self.assertIn("def clear_visemes(self, generation=None)", source)
        self.assertIn("widget.clear_visemes(generation)", source)

    def test_avatar_widget_rejects_older_generation_and_syncs_page_reload(self):
        source = (ROOT / "app" / "gui" / "avatar_creator.py").read_text(encoding="utf-8")
        self.assertIn("self._viseme_generation = 0", source)
        self.assertIn("self._viseme_lock = threading.Lock()", source)
        self.assertIn("generation < self._viseme_generation", source)
        self.assertIn("window.setBatmanVisemeGeneration", source)
        self.assertIn("def clear_visemes(self, generation=None)", source)

    def test_classic_hud_also_rejects_stale_generation(self):
        source = (ROOT / "app" / "gui" / "hud.py").read_text(encoding="utf-8")
        self.assertIn("self._viseme_generation = 0", source)
        self.assertIn("self._viseme_lock = threading.Lock()", source)
        self.assertIn("generation < self._viseme_generation", source)
        self.assertIn("def clear_visemes(self, generation=None)", source)

    def test_preview_checks_generation_before_accepting_schedule(self):
        source = (ROOT / "app" / "dashboard" / "static" / "avatar_preview.html").read_text(encoding="utf-8")
        self.assertIn("createBatmanVisemeGenerationGuard", source)
        self.assertIn("if (!visemeGeneration.accepts(generation)) return false;", source)
        self.assertIn("window.clearBatmanVisemeSchedule = (generation) =>", source)


if __name__ == "__main__":
    unittest.main()
