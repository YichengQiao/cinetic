"""Look up a time in the decoded pictures, including a change in cadence."""

import csv
import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REVIEW = Path(__file__).resolve().parents[1] / "skills/cinetic-studio/scripts/review.py"


class ReviewTiming(unittest.TestCase):
    def test_contact_at_rate_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            movie = Path(tmp) / "click.mp4"
            # The click falls entirely inside picture 20, immediately after the rate change.
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=96x54:r=30:d=3",
                "-f", "lavfi", "-i",
                "aevalsrc='if(between(t,2.005,2.026),0.5*sin(2*PI*800*t),0)':s=48000:d=3",
                "-vf", "select='if(lt(n,60),not(mod(n,3)),1)'", "-fps_mode", "vfr",
                "-c:v", "libx264", "-bf", "2", "-c:a", "aac", str(movie),
            ], check=True)
            cues = Path(tmp) / "cues.csv"
            cues.write_text("frame,action\n20,click\n22,within 75 ms\n")
            out = Path(tmp) / "proof"
            result = subprocess.run([
                sys.executable, str(REVIEW), str(movie), "--out", str(out),
                "--at", "2", "--seconds", "3", "--cues", str(cues), "--html",
            ], capture_output=True, text=True)
            with (out / "delta.csv").open(newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[20]["seconds"], "2.000000")
            self.assertEqual(max(rows, key=lambda r: float(r["mono_peak_dbfs"]))["frame"], "20")
            report = json.loads((out / "report.json").read_text())
            self.assertAlmostEqual(report["seconds"], 3, places=5)
            self.assertEqual(report["contacts"][0]["peak_offset"], 0)
            self.assertGreater(report["contacts"][0]["at_dbfs"], -10)
            self.assertEqual(report["contacts"][1]["peak_offset"], -2)
            page = (out / "index.html").read_text(encoding="utf8")
            data, _ = json.JSONDecoder().raw_decode(page.split("const data=", 1)[1])
            self.assertEqual(data["edges"][:-1], [float(r["seconds"]) for r in rows])
            self.assertEqual(data["edges"][-1], report["seconds"])
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_missing_timestamps(self):
        lookup = runpy.run_path(str(REVIEW))["frame_at"]
        self.assertEqual(lookup(0.2, [], None, 30, 30), 6)
        self.assertEqual(lookup(0.999, [], None, 30, 30), 29)
        self.assertEqual(lookup(1, [], None, 30, 30), 30)

    def test_variable_rate(self):
        with tempfile.TemporaryDirectory() as tmp:
            movie = Path(tmp) / "two rates.mp4"
            # 20 frames at 10 fps, then 30 at 30 fps. The cut is frame 20.
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=96x54:r=30:d=3",
                "-vf", "select='if(lt(n,60),not(mod(n,3)),1)'", "-fps_mode", "vfr",
                "-c:v", "libx264", "-bf", "2", "-output_ts_offset", "4", str(movie),
            ], check=True)
            out = Path(tmp) / "proof"
            cmd = [sys.executable, str(REVIEW), str(movie), "--silent", "--out", str(out)]
            subprocess.run([*cmd, "--at", "0", "1.91", "2", "2.1", "2.966667", "--frame", "7"],
                           check=True, stdout=subprocess.DEVNULL)
            strips = sorted(p.name for p in out.glob("strip-*.png"))
            self.assertEqual(strips, [f"strip-{i:05}.png" for i in (0, 7, 19, 20, 23, 49)])
            report = json.loads((out / "report.json").read_text())
            self.assertTrue(report["inspect"]["irregular_timestamps"])
            for time in ("-0.001", "nan", "inf", "4"):
                failed = subprocess.run([*cmd, "--at", time], capture_output=True, text=True)
                self.assertNotEqual(failed.returncode, 0)
                self.assertNotIn("Traceback", failed.stderr)

            # A stream-copy trim can keep the first five packets as invisible preroll.
            trimmed = Path(tmp) / "trim.mp4"
            subprocess.run([
                "ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(movie), "-c", "copy", str(trimmed),
            ], check=True)
            proof = Path(tmp) / "trimmed"
            subprocess.run([
                sys.executable, str(REVIEW), str(trimmed), "--silent", "--out", str(proof),
                "--at", "1.6",
            ], check=True, stdout=subprocess.DEVNULL)
            self.assertEqual(list(proof.glob("strip-*.png")), [proof / "strip-00018.png"])
