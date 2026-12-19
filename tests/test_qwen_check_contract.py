from pathlib import Path
import re
import unittest


class QwenAcceptanceContractTests(unittest.TestCase):
    def test_arabic_city_accepts_normal_definite_article_variants(self):
        path = Path(__file__).resolve().parents[1] / "checks" / "qwen.py"
        source = path.read_text(encoding="utf-8")
        self.assertIn("r'(?:ال)?قاهر[ةه]'", source)
        matcher = re.compile(r"(?:ال)?قاهر[ةه]")
        for answer in ("قاهرة", "القاهرة", "قاهره", "القاهره"):
            with self.subTest(answer=answer):
                self.assertIsNotNone(matcher.fullmatch(answer))
        self.assertIn("timeout=360", source)
        self.assertIn("for trial in range(1, 4)", source)

    def test_actual_qwen_weights_remain_required_and_local_only(self):
        path = Path(__file__).resolve().parents[1] / "checks" / "qwen.py"
        source = path.read_text(encoding="utf-8")
        self.assertIn("MODEL = 'qwen3:4b'", source)
        self.assertIn("trust_env=False", source)
        self.assertIn("temperature=0", source)


if __name__ == "__main__":
    unittest.main()
