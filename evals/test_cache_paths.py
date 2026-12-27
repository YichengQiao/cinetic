"""Keep a render resumable when the generated parts exceed a normal Windows path."""

import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/cinetic-studio/scripts"))
try:
    import stage
finally:
    sys.path.pop(0)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requires FFmpeg")
class CachePaths(unittest.TestCase):
    def test_deep_cache_resume(self):
        parent = tempfile.gettempdir()
        local = os.name == "nt" and not parent.startswith("\\")
        if local:
            # Let TemporaryDirectory remove the long part names too.
            parent = "\\\\?\\" + parent
        with tempfile.TemporaryDirectory(dir=parent) as raw:
            root = Path(raw[4:] if local else raw)
            cache = root / "剪辑 #1 🎬"
            while len(str(cache)) < 228:
                cache /= "approved shots"
            if local:
                # Reach the Windows working directory limit, counting the emoji as two units.
                padding = 258 - len(str(cache).encode("utf-16-le")) // 2
                cache = cache.with_name(cache.name + "a" * padding)
            calls = []

            def scene(t, frame):
                calls.append(frame)
                return np.full((96, 54, 3), 12 * frame, np.uint8)

            options = dict(seconds=0.2, width=54, height=96, fps=60, cache=cache, inputs=[__file__], chunk=6)
            stage.render(scene, root / "first.mp4", **options)
            self.assertEqual(calls, list(range(12)))
            calls.clear()
            report = stage.render(scene, root / "second.mp4", **options)
            self.assertEqual(report, [(0, 6, "reused"), (6, 12, "reused")])
            self.assertEqual(calls, [])
            self.assertEqual((root / "first.mp4").read_bytes(), (root / "second.mp4").read_bytes())

            if local:
                options["cache"] = cache.with_name(cache.name + "b")
                with self.assertRaisesRegex(ValueError, "shorter cache path"):
                    stage.render(scene, root / "too-deep.mp4", **options)
                self.assertEqual(calls, [])
                self.assertFalse((root / "too-deep.mp4").exists())

    def test_deep_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "剪辑 #1 🎬"
            # The final names fit in MAX_PATH, but generated staging files do not.
            padding = 240 - len(str(folder).encode("utf-16-le")) // 2
            folder = folder.with_name(folder.name + "a" * padding)
            direct = folder / "direct.mp4"
            cached = folder / "cached.mp4"
            joined = folder / "joined.mp4"
            final = folder / "final.mp4"

            def scene(t, frame):
                return np.full((96, 54, 3), 8 * frame, np.uint8)

            options = dict(seconds=1, width=54, height=96, fps=30, threads=1)
            stage.render(scene, direct, **options)
            stage.render(scene, cached, cache=Path(tmp) / "cache", inputs=[__file__], chunk=15, **options)
            self.assertEqual(stage.stitch([(0, 30, cached)], joined, fps=30), 30)
            tone = np.sin(2 * np.pi * 997 * np.arange(stage.RATE) / stage.RATE)
            stage.finish(joined, final, 1, 30, np.column_stack((tone, tone)))
            self.assertEqual(set(folder.iterdir()), {direct, cached, joined, final})
