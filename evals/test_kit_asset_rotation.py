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
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = temp.name

    def command(self, *args):
        return subprocess.check_output(args, cwd=self.folder, timeout=30)

    def rotate(self, source, target):
        if b"-display_rotation" in self.command("ffmpeg", "-hide_banner", "-h", "full"):
            self.command("ffmpeg", "-v", "error", "-display_rotation", "90", "-i", source, "-c", "copy", target)
        else:
            self.command("ffmpeg", "-v", "error", "-i", source, "-c", "copy", "-metadata:s:v:0", "rotate=90", target)

    def test_non_square_pixels(self):
        run = self.command
        # The 80x160 box is a square on screen. The whole clip plays at 640x360.
        run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x360:r=10:d=0.6",
            "-vf", "drawbox=x=120:y=100:w=80:h=160:color=white:t=fill,setsar=2",
            "-c:v", "libx264", "wide.mp4")
        self.rotate("wide.mp4", "turn.mp4")

        def check(file, size):
            video, = json.loads(run("ffprobe", "-v", "error", "-show_streams", "-of", "json", file))["streams"]
            self.assertEqual((video["width"], video["height"]), size)
            self.assertEqual(video["sample_aspect_ratio"], "1:1")

        run("node", ASSETS, "plate", "sky", "--from", "wide.mp4", "--to", ".")
        check("sky.mp4", (640, 360))
        run("node", ASSETS, "grade", "turn.mp4", "--aspect", "9:16", "--strength", "0", "--no-check", "--out", ".")
        check("turn.natural.mp4", (360, 640))
        run("node", ASSETS, "sheet", "turn.mp4")
        pixels = run("ffmpeg", "-v", "error", "-i", "sheet.png", "-vf", "crop=400:224:12:12",
                     "-frames:v", "1", "-pix_fmt", "gray", "-f", "rawvideo", "-")
        box = [divmod(i, 400) for i, value in enumerate(pixels) if value > 190]
        self.assertTrue(box)
        rows, cols = zip(*box)
        self.assertAlmostEqual(max(rows) - min(rows), max(cols) - min(cols), delta=2)

    def test_phone_video(self):
        run = self.command

        def dimensions(file):
            movie, = json.loads(run("node", ASSETS, "probe", file, "--json"))
            return movie["width"], movie["height"]

        # The white stripe at the left should end up at the bottom after a quarter turn.
        run("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=640x360:r=10:d=0.5",
            "-vf", "drawbox=x=0:y=0:w=160:h=360:color=white:t=fill",
            "-c:v", "libx264", "-threads:v", "1", "source.mp4")
        self.rotate("source.mp4", "phone.mp4")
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
