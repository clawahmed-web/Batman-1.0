"""Installer patch 6: parts are split with checksums and joined only when they check."""
import json
import tempfile
import unittest
from pathlib import Path

from core import installer_parts as parts


class PartsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.bundle = self.base / "batman-setup-1.0.exe"
        self.bundle.write_bytes(bytes(range(256)) * 40)  # 10240 bytes
        self.out = self.base / "parts"

    def split(self, part_size=4096):
        return parts.split(self.bundle, self.out, part_size=part_size)

    def test_split_writes_the_expected_number_of_parts(self):
        result = self.split()
        self.assertEqual(result["bundle_body"]["parts"], 3)
        self.assertEqual([item["index"] for item in result["parts"]], [0, 1, 2])

    def test_each_part_has_a_line_in_the_checksum_file(self):
        self.split()
        sums = parts.read_sums(self.out)
        self.assertEqual(sorted(sums), ["batman-setup-1.0.exe.part-0",
                                        "batman-setup-1.0.exe.part-1",
                                        "batman-setup-1.0.exe.part-2"])
        self.assertTrue(all(len(item["sha256"]) == 64 for item in sums.values()))

    def test_the_bundle_record_holds_the_whole_file_digest(self):
        self.split()
        body = parts.read_bundle(self.out)
        self.assertEqual(body["size"], 10240)
        self.assertEqual(body["sha256"], parts._digest(self.bundle))

    def test_verify_passes_on_a_clean_split(self):
        self.split()
        self.assertTrue(parts.verify(self.out)["ok"])

    def test_a_tampered_part_is_caught_by_name(self):
        self.split()
        target = self.out / "batman-setup-1.0.exe.part-1"
        data = bytearray(target.read_bytes())
        data[0] ^= 0xFF
        target.write_bytes(bytes(data))
        report = parts.verify(self.out)
        self.assertFalse(report["ok"])
        self.assertEqual(report["problems"][0]["problem"], "checksum-mismatch")
        self.assertIn("part-1", report["problems"][0]["name"])

    def test_a_missing_part_is_caught(self):
        self.split()
        (self.out / "batman-setup-1.0.exe.part-2").unlink()
        report = parts.verify(self.out)
        self.assertEqual(report["problems"][0]["problem"], "missing")

    def test_a_part_that_is_not_listed_is_caught(self):
        self.split()
        (self.out / "batman-setup-1.0.exe.part-9").write_bytes(b"extra")
        report = parts.verify(self.out)
        self.assertIn("not-listed", [item["problem"] for item in report["problems"]])

    def test_a_gap_in_the_numbering_is_caught(self):
        self.split()
        (self.out / "batman-setup-1.0.exe.part-1").rename(self.out / "batman-setup-1.0.exe.part-4")
        sums = parts.read_sums(self.out)
        sums["batman-setup-1.0.exe.part-4"] = sums.pop("batman-setup-1.0.exe.part-1")
        (self.out / parts.SUMS_NAME).write_text(
            "".join(f"{item['sha256']}  {name}\n" for name, item in sums.items()), encoding="utf-8")
        report = parts.verify(self.out)
        self.assertIn("numbering", " ".join(item["problem"] for item in report["problems"]))

    def test_join_rebuilds_the_bundle_byte_for_byte(self):
        self.split()
        result = parts.join(self.out, self.base / "joined.exe")
        self.assertEqual(Path(result["output"]).read_bytes(), self.bundle.read_bytes())
        self.assertEqual(result["sha256"], parts._digest(self.bundle))

    def test_join_refuses_tampered_parts_and_leaves_nothing_behind(self):
        self.split()
        target = self.out / "batman-setup-1.0.exe.part-0"
        target.write_bytes(b"tampered")
        output = self.base / "joined.exe"
        with self.assertRaises(parts.PartsError):
            parts.join(self.out, output)
        self.assertFalse(output.exists())
        self.assertEqual([p.name for p in self.base.iterdir() if p.suffix == ".joining"], [])

    def test_join_refuses_when_the_part_count_disagrees_with_the_record(self):
        self.split()
        body = json.loads((self.out / parts.BUNDLE_NAME).read_text(encoding="utf-8"))
        body["parts"] = 7
        (self.out / parts.BUNDLE_NAME).write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaises(parts.PartsError):
            parts.join(self.out, self.base / "joined.exe")

    def test_a_folder_without_checksums_cannot_be_verified(self):
        self.out.mkdir()
        with self.assertRaises(parts.PartsError):
            parts.verify(self.out)

    def test_a_malformed_checksum_line_is_refused(self):
        self.out.mkdir()
        (self.out / parts.SUMS_NAME).write_text("this line has no double space\n", encoding="utf-8")
        with self.assertRaises(parts.PartsError):
            parts.read_sums(self.out)

    def test_a_bundle_that_does_not_exist_is_refused(self):
        with self.assertRaises(parts.PartsError):
            parts.split(self.base / "nope.exe", self.out, part_size=10)


if __name__ == "__main__":
    unittest.main()
