"""Reading-pace notes for unspaced captions in the script rehearsal."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "cinetic-studio" / "scripts"))
import review  # noqa: E402

UNASSESSED = "The whitespace-based reading-pace check did not assess this unspaced caption. Review its actual visible interval."
PACE = "Try this phrase on mute. Are any of its words already familiar?"


def plan(line, until=30):
    return [{"frame": 0, "kind": "product", "label": "intro", "line": line,
             "role": "subject", "readable": 0, "read_until": until, "sample": 10}]


class ScriptReadingPaceTests(unittest.TestCase):
    def check(self, line, until=30):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "edit.json"
            path.write_text(json.dumps(plan(line, until)), encoding="utf-8")
            return review.edit_plan(path, 240, 60, launch=True)

    def test_unspaced_caption_is_marked_unassessed(self):
        for until in (30, 180):
            with self.subTest(until=until):
                report = self.check("你的剪辑代理可以把一句话变成影片", until)
                row = report["script"]["lines"][0]
                self.assertEqual((row["words"], row["seconds"]), (1, until / 60))
                self.assertIn([0, UNASSESSED], report["questions"])
                self.assertEqual(row["pace_note"], UNASSESSED)

    def test_spaced_caption_uses_the_reading_pace_question(self):
        report = self.check("Your editing agent turns a sentence into a film")
        self.assertIn([0, PACE], report["questions"])
        self.assertNotIn([0, UNASSESSED], report["questions"])
        self.assertEqual(report["script"]["lines"][0]["pace_note"], PACE)
        self.assertNotIn("pace_note", self.check("One two", 180)["script"]["lines"][0])

    def test_attached_marks_do_not_count_as_another_character(self):
        for single in ("辻\U000e0100", "⚙\ufe0f", "1\ufe0f\u20e3", "क\u093c", "ก\u0e34"):
            for suffix in ("", "版"):
                line = single + suffix
                with self.subTest(line=line):
                    report = self.check(line)
                    row = report["script"]["lines"][0]
                    self.assertEqual(row["line"], line)
                    self.assertEqual(row.get("pace_note"), UNASSESSED if suffix else None)
                    self.assertEqual([0, UNASSESSED] in report["questions"], bool(suffix))

    def test_single_character_caption_is_not_flagged(self):
        for line in ("你", "が", "か\u3099", "한", "\u1112\u1161\u11ab", "é", "e\u0301"):
            with self.subTest(line=line):
                report = self.check(line)
                self.assertEqual(report["questions"], [[0, "Does the final frame identify the product?"]])
                row = report["script"]["lines"][0]
                self.assertEqual(row["line"], line)
                self.assertNotIn("pace_note", row)


if __name__ == "__main__":
    unittest.main()
