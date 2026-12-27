"""Join sheets should show the same proportions as playback."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import cv2
import numpy as np

FRAMES = Path(__file__).resolve().parents[1] / "skills/cinetic/kit/scripts/frames.mjs"


@unittest.skipUnless(shutil.which("node"), "The film kit needs Node.js")
class JoinAspectTests(unittest.TestCase):
    def test_anamorphic_join_before_and_after_rotation(self):
        # 144x108 at SAR 4:3 plays at 16:9. A 24x32 mark should appear square.
        with tempfile.TemporaryDirectory() as folder:
            wide = Path(folder) / "wide.mp4"
            tall = Path(folder) / "tall.mp4"
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=144x108:r=3:d=1",
                "-vf", "drawbox=x=24:y=22:w=24:h=32:color=white:t=fill:enable='eq(n,1)',setsar=4/3",
                "-c:v", "libx264", "-threads", "1", wide,
            ], check=True)
            help_text = subprocess.check_output(["ffmpeg", "-hide_banner", "-h", "full"])
            modern = b"-display_rotation" in help_text
            subprocess.run([
                "ffmpeg", "-v", "error", *(["-display_rotation", "90"] if modern else []),
                "-i", wide, "-c", "copy", *([] if modern else ["-metadata:s:v:0", "rotate=90"]), tall,
            ], check=True)

            # A camera can store the turn in the H.264 frames instead of the MP4 track.
            frame_turn = Path(folder) / "frame-turn.mp4"
            subprocess.run([
                "ffmpeg", "-v", "error", "-i", wide, "-c", "copy",
                "-bsf:v", "h264_metadata=display_orientation=insert:rotate=90", frame_turn,
            ], check=True)

            for movie, width, height, band in [(wide, 960, 540, 48), (tall, 540, 960, 32),
                                               (frame_turn, 540, 960, 32)]:
                with self.subTest(movie=movie.name):
                    subprocess.run([
                        "node", FRAMES, "joins", "--file", movie, "--at", "1", "--pad", "1",
                        "--out", folder,
                    ], cwd=folder, check=True, stdout=subprocess.DEVNULL)
                    png = Path(folder) / f"{movie.stem}-final-join-1.png"
                    image = cv2.imdecode(np.frombuffer(png.read_bytes(), np.uint8), 0)
                    self.assertEqual(image.shape, (height + band, 3 * width))
                    # Ignore the caption and the outline around the middle cell.
                    cell = image[band + 60:-8, width + 8:2 * width - 8]
                    # Measure at half brightness to include the scaled edges.
                    y, x = np.where(cell >= 128)
                    self.assertAlmostEqual(int(np.ptp(x)) + 1, 160, delta=2)
                    self.assertAlmostEqual(int(np.ptp(y)) + 1, 160, delta=2)
                    cx, cy = (240, 190) if movie == wide else (190, 720)
                    self.assertAlmostEqual(x.mean() + 8.5, cx, delta=1)
                    self.assertAlmostEqual(y.mean() + 60.5, cy, delta=1)
