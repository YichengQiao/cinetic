"""Exercise the proposed output preflight on a native, case-sensitive Linux filesystem."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1] / "skills/cinetic/kit"
SCRIPT = KIT / "scripts/assets.mjs"


@unittest.skipUnless(sys.platform == "linux", "requires Linux file symlinks")
class GradeLinks(unittest.TestCase):
    def test_node_suite(self):
        subprocess.run(["node", "--test", "evals/asset-outputs.mjs"], cwd=KIT, check=True, timeout=90)

    def test_link_targets(self):
        for mode in ("forward", "backward", "chain", "common", "directory", "live", "distinct", "refresh"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(prefix="Grade #1 ") as tmp:
                root = Path(tmp)
                folder = root / "grades"
                folder.mkdir()
                a, b = (folder / f"{name}.natural.mp4" for name in ("blue", "red"))
                target = folder / "shared.mp4"

                def ff(*args):
                    return subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", *args],
                                                   cwd=root, timeout=15)

                def clip(file, color):
                    ff("-f", "lavfi", "-i", f"color={color}:s=320x180:r=10:d=0.2",
                       "-c:v", "libx264", "-threads:v", "1", file)

                clip("red.mp4", "red")
                clip("blue.mp4", "blue")
                if mode in ("live", "refresh"):
                    clip(target, "green")
                    before = target.read_bytes()
                if mode == "forward":
                    a.symlink_to(b.name)
                elif mode == "backward":
                    b.symlink_to(a.name)
                elif mode == "directory":
                    (root / "alias").symlink_to(folder, target_is_directory=True)
                    b.symlink_to("../alias/" + a.name)
                elif mode == "distinct":
                    a.symlink_to("Blue.mp4")
                    b.symlink_to("blue.mp4")
                else:
                    if mode == "chain":
                        (folder / "middle").symlink_to(target.name)
                        a.symlink_to("middle")
                    else:
                        a.symlink_to(target.name)
                    if mode != "refresh":
                        b.symlink_to(target)
                result = subprocess.run(["node", SCRIPT, "grade", "blue.mp4", "red.mp4",
                                         "--out", folder, "--strength", "0", "--no-check"],
                                        cwd=root, capture_output=True, timeout=30)
                if mode in ("distinct", "refresh"):
                    self.assertEqual(result.returncode, 0, result.stderr)
                    for path, channel in ((a, 2), (b, 0)):
                        pixel = ff("-i", path, "-vf", "scale=1:1", "-frames:v", "1",
                                   "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
                        self.assertGreater(pixel[channel], 180)
                else:
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(b"same output", result.stderr)
                    if mode == "live":
                        self.assertEqual(target.read_bytes(), before)
                    else:
                        self.assertFalse(a.exists() or b.exists())
