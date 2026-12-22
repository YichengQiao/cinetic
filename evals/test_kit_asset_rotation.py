"""Kit crops must use the frame FFmpeg presents to its filters."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ASSETS = Path(__file__).resolve().parents[1] / "skills/cinetic/kit/scripts/assets.mjs"


@unittest.skipUnless(all(shutil.which(t) for t in ("node", "ffmpeg", "ffprobe")), "requires Node and FFmpeg")
class AssetRotation(unittest.TestCase):
    def test_phone_video(self):
        with tempfile.TemporaryDirectory() as folder:
            def run(*args):
                return subprocess.check_output(args, cwd=folder, timeout=30)

            def dimensions(file):
                movie, = json.loads(run("node", ASSETS, "probe", file, "--json"))
                return movie["width"], movie["height"]

            # The white stripe at the left should end up at the bottom after a quarter turn.
            run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=640x360:r=10:d=0.5",
                "-vf", "drawbox=x=0:y=0:w=160:h=360:color=white:t=fill",
                "-c:v", "libx264", "-threads:v", "1", "source.mp4")
            if b"-display_rotation" in run("ffmpeg", "-hide_banner", "-h", "full"):
                run("ffmpeg", "-v", "error", "-display_rotation", "90", "-i", "source.mp4", "-c", "copy", "phone.mp4")
            else:
                run("ffmpeg", "-v", "error", "-i", "source.mp4", "-c", "copy", "-metadata:s:v:0", "rotate=90", "phone.mp4")
            self.assertEqual(dimensions("source.mp4"), (640, 360))
            self.assertEqual(dimensions("phone.mp4"), (360, 640))
            run("node", ASSETS, "grade", "phone.mp4", "--aspect", "9:16", "--strength", "0", "--no-check", "--out", ".")
            self.assertEqual(dimensions("phone.natural.mp4"), (360, 640))
            pixels = run("ffmpeg", "-v", "error", "-i", "phone.natural.mp4", "-frames:v", "1",
                         "-pix_fmt", "gray", "-f", "rawvideo", "-")
            self.assertEqual(len(pixels), 360 * 640)
            self.assertLess(pixels[80 * 360 + 180], 30)
            self.assertGreater(pixels[560 * 360 + 180], 220)
            run("node", ASSETS, "plate", "sky", "--from", "phone.mp4", "--to", ".")
            self.assertEqual(dimensions("sky.mp4"), (360, 202))
