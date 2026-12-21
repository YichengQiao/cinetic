"""Exercise the kit's stream-copy join without a browser or downloaded media."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/cinetic/kit/scripts/frames.mjs"


@unittest.skipUnless(shutil.which("node") and shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "requires Node and FFmpeg")
class KitJoinTests(unittest.TestCase):
    def test_custom_output_without_default_out_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            clips = root / "Rudy's clips"
            clips.mkdir()
            for name, color in (("a", "red"), ("b", "blue")):
                subprocess.run([
                    "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    f"color=c={color}:s=32x32:r=10:d=0.2", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", str(clips / f"{name}.mp4"),
                ], check=True, capture_output=True, timeout=15)
            command = ["node", str(SCRIPT), "join", "Rudy's clips/a.mp4", "Rudy's clips/b.mp4"]
            for target in ("custom/joined.mp4", "out/main.mp4"):
                result = subprocess.run(command + ["--out", target], cwd=root,
                                        capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)
                probe = subprocess.run([
                    "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                    "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", target,
                ], cwd=root, check=True, capture_output=True, text=True, timeout=15)
                self.assertEqual(probe.stdout.strip(), "4")
                self.assertEqual([p.name for p in (root / target).parent.iterdir()], [Path(target).name])
                if target.startswith("custom/"):
                    self.assertFalse((root / "out").exists())
            (root / "invalid.mp4").write_bytes(b"not a video")
            failed = subprocess.run([
                "node", str(SCRIPT), "join", "invalid.mp4", "Rudy's clips/b.mp4",
                "--out", "failed/result.mp4",
            ], cwd=root, capture_output=True, text=True, timeout=15)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(list((root / "failed").iterdir()), [])

    def test_failed_join_does_not_replace_existing_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                "color=c=red:s=32x32:r=10:d=0.2", "-c:v", "libx264",
                "-pix_fmt", "yuv420p", str(root / "valid.mp4"),
            ], check=True, capture_output=True, timeout=15)
            (root / "out").mkdir()
            target = root / "out/result.mp4"
            (root / "broken.mp4").write_bytes(b"not a video")
            for parts in (("valid.mp4", "missing.mp4"), ("missing.mp4", "valid.mp4"),
                          ("valid.mp4", "broken.mp4"), ("valid.mp4", "broken.mp4", "valid.mp4")):
                with self.subTest(parts=parts):
                    target.write_bytes(b"previous output")
                    result = subprocess.run([
                        "node", str(SCRIPT), "join", *parts, "--out", str(target),
                    ], cwd=root, capture_output=True, text=True, timeout=15)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn("joined:", result.stdout)
                    self.assertEqual(target.read_bytes(), b"previous output")
                    self.assertEqual(list(target.parent.iterdir()), [target])

    def test_join_refuses_to_overwrite_a_source_clip(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "out").mkdir()
            source = root / "out/main.mp4"
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                "color=c=red:s=32x32:r=10:d=0.2", "-c:v", "libx264",
                "-pix_fmt", "yuv420p", str(source),
            ], check=True, capture_output=True, timeout=15)
            original = source.read_bytes()
            (root / "b.mp4").write_bytes(original)
            command = ["node", str(SCRIPT), "join", "out/main.mp4", "b.mp4", "b.mp4"]
            targets = [[], ["--out", "out/main.mp4"], ["--out", "./out/main.mp4"]]
            try:
                (root / "alias.mp4").hardlink_to(source)
            except OSError:
                pass  # Some filesystems do not support hard links.
            else:
                targets.append(["--out", "alias.mp4"])
            for options in targets:
                with self.subTest(options=options):
                    result = subprocess.run(command + options, cwd=root, capture_output=True,
                                            text=True, timeout=15)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("overwrite", result.stderr)
                    self.assertEqual(source.read_bytes(), original)
