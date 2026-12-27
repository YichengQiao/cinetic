"""Exercise the sheet compositor with the filters in the installed FFmpeg build."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "skills/cinetic/kit/scripts/assets.mjs"


@unittest.skipUnless(shutil.which("node") and shutil.which("ffmpeg"), "Needs Node.js and FFmpeg")
class SheetLabelTests(unittest.TestCase):
    def test_sheet_keeps_both_pictures_with_or_without_drawtext(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for colour in ("red", "blue"):
                subprocess.run([
                    "ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color={colour}:s=160x90",
                    "-frames:v", "1", "-threads", "1", root / f"{colour}.png",
                ], check=True)
            result = subprocess.run([
                "node", ASSETS, "sheet", "red.png", "blue.png", "--cell", "160", "--out", "sheet.png",
            ], cwd=root, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"2 cells (0 missing)", result.stdout)
            filters = subprocess.check_output(["ffmpeg", "-hide_banner", "-filters"])
            if b"drawtext" not in filters:
                self.assertIn(b"cells run left to right", result.stdout)
                self.assertNotIn(b"Labels:", result.stdout)
            row = subprocess.check_output([
                "ffmpeg", "-v", "error", "-i", root / "sheet.png", "-vf", "crop=iw:1:0:57",
                "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
            ])
            for x, channel in ((92, 0), (264, 2)):
                rgb = row[3 * x:3 * x + 3]
                self.assertGreater(rgb[channel], max(rgb[:channel] + rgb[channel + 1:]) + 100)
