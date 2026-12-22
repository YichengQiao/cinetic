"""Read the last few cells of a join sheet after a stream-copy trim."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import cv2
import numpy as np

FRAMES = Path(__file__).resolve().parents[1] / "skills/cinetic/kit/scripts/frames.mjs"


@unittest.skipUnless(shutil.which("node"), "The film kit needs Node.js")
class JoinEdges(unittest.TestCase):
    def test_trimmed_tail_repeats_the_last_visible_picture(self):
        with tempfile.TemporaryDirectory() as tmp:
            # One long GOP. The first five packets remain as preroll after the cut.
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=160x32:r=10:d=2",
                "-vf", "drawbox=c=blue:t=fill:enable='eq(n,19)'",
                "-c:v", "libx264", "-g", "30", "-sc_threshold", "0", "-bf", "0", "source.mp4",
            ], cwd=tmp, check=True)
            subprocess.run([
                "ffmpeg", "-v", "error", "-ss", "0.5", "-i", "source.mp4", "-c", "copy", "cut.mp4",
            ], cwd=tmp, check=True)
            subprocess.run([
                "node", FRAMES, "joins", "--file", "cut.mp4", "--at", "14", "--pad", "2", "--out", ".",
            ], cwd=tmp, check=True, stdout=subprocess.DEVNULL)
            png = Path(tmp) / "cut-final-join-14.png"
            sheet = cv2.imdecode(np.frombuffer(png.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
            # Frames 12, 13, 14 and two cells clamped to 14. Sample below the labels.
            blue, _, red = sheet[144, 480::960].T
            self.assertEqual((red > 200).tolist(), [True, True, False, False, False])
            self.assertEqual((blue > 200).tolist(), [False, False, True, True, True])
