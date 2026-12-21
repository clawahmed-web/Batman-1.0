"""Arabic transcript articulation hints must complement, not replace, PCM timing."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from core.viseme import VISEMES, coverage, text_to_visemes


class ArabicVisemeTests(unittest.TestCase):
    def test_common_arabic_words_produce_articulation_hints(self):
        result = text_to_visemes("مرحبا")
        self.assertEqual([name for name, _ in result], ["MBP", "R", "K", "MBP", "AA"])
        self.assertTrue(all(name in VISEMES for name, _ in result))

    def test_arabic_sentence_with_spaces_and_punctuation_is_supported(self):
        result = text_to_visemes("أهلاً وسهلاً!")
        self.assertTrue(result)
        self.assertIn("REST", [name for name, _ in result])
        self.assertGreaterEqual(coverage("أهلاً وسهلاً!"), 0.55)

    def test_arabic_diacritics_do_not_become_phoneme_tokens(self):
        plain = text_to_visemes("مرحبا")
        vocalized = text_to_visemes("مَرْحَبًا")
        self.assertEqual([name for name, _ in plain], [name for name, _ in vocalized])

    def test_arabic_mapping_does_not_change_latin_digraph_rules(self):
        self.assertEqual([name for name, _ in text_to_visemes("sh")], ["S"])
        self.assertEqual([name for name, _ in text_to_visemes("phone")],
                         ["FV", "O", "N", "E"] if False else ["FV", "O", "N", "E"])

    def test_unsupported_scripts_keep_safe_audio_only_fallback(self):
        self.assertEqual(text_to_visemes("你好世界"), [])
        self.assertEqual(text_to_visemes("नमस्ते"), [])


if __name__ == "__main__":
    unittest.main()
