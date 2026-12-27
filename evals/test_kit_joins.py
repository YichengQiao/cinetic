"""Read back the frame numbers in join sheets cut from a finished film."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import cv2
import numpy as np

FRAMES = Path(__file__).resolve().parents[1] / "skills/cinetic/kit/scripts/frames.mjs"


@unittest.skipUnless(shutil.which("node"), "The film kit needs Node.js")
class JoinSheetTests(unittest.TestCase):
    def test_moves_across_a_full_selection_batch(self):
        # Each frame carries its number in eight black or white vertical bars.
        # A wide, short clip keeps the scaled sheets small.
        bits = (np.arange(180)[:, None] >> np.arange(8)) & 1
        pixels = np.repeat(np.repeat(bits[:, None, :], 16, axis=1), 20, axis=2)
        with tempfile.TemporaryDirectory() as folder:
            movie = Path(folder) / "proof.mkv"
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray",
                "-s", "160x16", "-r", "30", "-i", "-", "-c:v", "ffv1", movie,
            ], input=(pixels * 255).astype(np.uint8).tobytes(), check=True)

            # Two lead frames, 24 in motion and four after, for 150 distinct frames.
            starts = [4, 40, 76, 112, 148]
            subprocess.run([
                "node", FRAMES, "joins", "--file", movie,
                "--at", ",".join(f"{start}+24" for start in starts), "--out", folder,
            ], cwd=folder, check=True, stdout=subprocess.DEVNULL)
            for start in starts:
                png = Path(folder) / f"proof-final-join-{start}.png"
                image = cv2.imdecode(np.frombuffer(png.read_bytes(), np.uint8), 0)
                # Six 960x96 cells per row, below a 48 px title band.
                bars = image[96::144, 60::120].reshape(30, 8)
                numbers = (bars > 128) @ (1 << np.arange(8))
                self.assertEqual(numbers.tolist(), list(range(start - 2, start + 28)))

    def test_sparse_selection_after_frame_rotation(self):
        # H.264 display orientation on the first picture can restart FFmpeg's
        # select counter. Distinguish the frames by their centre brightness.
        levels = 30 + 12 * np.arange(16, dtype=np.uint8)
        pixels = np.broadcast_to(levels[:, None, None], (16, 90, 160))
        with tempfile.TemporaryDirectory() as folder:
            movie = Path(folder) / "turned.mp4"
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray",
                "-s", "160x90", "-r", "8", "-i", "-", "-pix_fmt", "yuv420p",
                "-c:v", "libx264", "-threads", "1", "-crf", "10", "-g", "8",
                "-bsf:v", "h264_metadata=display_orientation=insert:rotate=90",
                "-output_ts_offset", "2", movie,
            ], input=pixels.tobytes(), check=True)
            # The raw stream has no packet timestamps. The decoder still gives each frame a time.
            raw = movie.with_suffix(".h264")
            subprocess.run([
                "ffmpeg", "-v", "error", "-i", movie, "-c", "copy",
                "-bsf:v", "h264_mp4toannexb", raw,
            ], check=True)
            for source in (movie, raw):
                with self.subTest(source=source.name):
                    out = Path(folder) / source.suffix[1:]
                    subprocess.run([
                        "node", FRAMES, "joins", "--file", source, "--at", "4,11",
                        "--pad", "1", "--out", out,
                    ], cwd=folder, check=True, stdout=subprocess.DEVNULL)
                    for start in (4, 11):
                        png = out / f"turned-final-join-{start}.png"
                        image = cv2.imdecode(np.frombuffer(png.read_bytes(), np.uint8), 0)
                        h, w = image.shape
                        centres = image[h // 2, w // 6::w // 3]
                        np.testing.assert_allclose(centres, levels[start - 1:start + 2], atol=4)

    def test_rotation_after_the_opening_shot(self):
        # Join two elementary streams. Only the second shot has an orientation SEI.
        with tempfile.TemporaryDirectory() as folder:
            movie = Path(folder) / "two-shots.h264"
            parts = []
            rotation = ["-bsf:v", "h264_metadata=display_orientation=insert:rotate=90"]
            for colour, turn in (("black", []), ("white", rotation)):
                parts.append(subprocess.check_output([
                    "ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color={colour}:s=96x96:r=8:d=1",
                    "-vf", "drawbox=color=gray:t=fill:enable='eq(n,1)'",
                    "-c:v", "libx264", "-threads", "1", "-bf", "0", *turn, "-f", "h264", "-",
                ]))
            movie.write_bytes(b"".join(parts))
            subprocess.run([
                "node", FRAMES, "joins", "--file", movie, "--at", "8",
                "--pad", "1", "--out", folder,
            ], cwd=folder, check=True, stdout=subprocess.DEVNULL)
            png = Path(folder) / "two-shots-final-join-8.png"
            image = cv2.imdecode(np.frombuffer(png.read_bytes(), np.uint8), 0)
            h, w = image.shape
            # The last black frame, the white cut and its grey successor.
            np.testing.assert_allclose(image[h // 2, w // 6::w // 3], [0, 255, 128], atol=4)
