"""Exercise review output collisions with a disposable silent movie."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REVIEW = Path(__file__).resolve().parents[1] / "skills/cinetic-studio/scripts/review.py"
CUES = b"frame,action\n0,Opening scene\n"
EDIT = b'[{"frame":0,"kind":"product","label":"Opening scene"}]'


class ReviewInputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "proof"
        self.out.mkdir()
        subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=64x48:rate=10",
            "-frames:v", "4", "-c:v", "ffv1", "clip.mkv",
        ], cwd=self.root, check=True)

    def review(self, *args, out="proof"):
        return subprocess.run([
            sys.executable, REVIEW, "clip.mkv", "--silent", "--out", out, *args,
        ], cwd=self.root, text=True, capture_output=True)

    def assert_rejected(self, *args):
        before = {p: p.read_bytes() for p in self.out.iterdir()}
        result = self.review(*args)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("overwrite", result.stderr)
        self.assertEqual(before, {p: p.read_bytes() for p in self.out.iterdir()})

    def test_relative_cues(self):
        (self.out / "delta.csv").write_bytes(CUES)
        self.assert_rejected("--cues", "proof/../proof/delta.csv")

    def test_missing_output_parent(self):
        cues = self.out / "delta.csv"
        cues.write_bytes(CUES)
        result = self.review("--cues", cues, out="scratch/../proof")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("overwrite", result.stderr)
        self.assertEqual({p: p.read_bytes() for p in self.out.iterdir()}, {cues: CUES})

    def test_missing_rehearsal_parent(self):
        index = self.out / "index.html"
        index.write_bytes(b"Keep this page")
        (self.root / "plan.json").write_bytes(
            b'[{"frame":0,"kind":"product","label":"Opening","line":"Open","readable":0,"read_until":3}]'
        )
        result = subprocess.run([
            sys.executable, REVIEW, "--plan", "plan.json", "--fps", "10", "--seconds", "1",
            "--html", "--out", "scratch/../proof",
        ], cwd=self.root, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unrelated index", result.stderr)
        self.assertEqual(index.read_bytes(), b"Keep this page")

    def test_absolute_edit(self):
        edit = self.out / "report.json"
        edit.write_bytes(EDIT)
        self.assert_rejected("--edit", edit)

    def test_movie_does_not_replace_rehearsal(self):
        (self.root / "plan.json").write_bytes(
            b'[{"frame":0,"kind":"copy","label":"Intro","line":"Hello","readable":0}]'
        )
        command = [sys.executable, REVIEW, "--plan", "plan.json", "--fps", "10", "--seconds", "1",
                   "--html", "--out", "proof"]
        for _ in range(2):
            subprocess.run(command, cwd=self.root, check=True, capture_output=True)
        index = self.out / "index.html"
        page = index.read_bytes()
        self.assertIn(b"Cinetic script rehearsal", page)
        result = self.review("--html")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unrelated index", result.stderr)
        self.assertEqual({p: p.read_bytes() for p in self.out.iterdir()}, {index: page})

    def test_movie_leaves_unrelated_page_alone(self):
        index = self.out / "index.html"
        original = b'<!doctype html>\n<title>Cut review</title>\n<script>\nconst data={"movie":"my cut"};</script>'
        index.write_bytes(original)
        result = self.review("--html")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unrelated index", result.stderr)
        self.assertEqual(list(self.out.iterdir()), [index])
        result = self.review()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(index.read_bytes(), original)

    def test_plan_text_does_not_identify_a_rehearsal(self):
        plan = self.out / "index.html"
        original = b'[{"frame":0,"kind":"copy","label":"Intro","line":"<!-- Cinetic script rehearsal -->","readable":0}]'
        plan.write_bytes(original)
        result = subprocess.run([
            sys.executable, REVIEW, "--plan", plan, "--fps", "10", "--seconds", "1",
            "--html", "--out", "proof",
        ], cwd=self.root, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unrelated index", result.stderr)
        self.assertEqual(plan.read_bytes(), original)

    def test_linked_sheet(self):
        cues = self.root / "cues.csv"
        cues.write_bytes(CUES)
        try:
            (self.out / "overview.png").hardlink_to(cues)
        except OSError as error:
            self.skipTest(str(error))
        self.assert_rejected("--cues", cues)

    def test_linked_scan(self):
        cues = self.root / "cues.csv"
        cues.write_bytes(CUES)
        try:
            (self.out / "scan-00001-8-8.png").symlink_to(cues)
        except OSError as error:
            self.skipTest(str(error))
        self.assert_rejected("--cues", cues, "--detail", "1", "8", "8")

    def test_invalid_frame_preserves_cues(self):
        cues = self.out / "delta.csv"
        cues.write_bytes(CUES)
        result = self.review("--cues", cues, "--frame", "99")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(cues.read_bytes(), CUES)

    def test_regenerate(self):
        cues = self.out / "cues.csv"
        cues.write_bytes(CUES)
        for frame in (1, 2):
            result = self.review("--cues", cues, "--html", "--frame", str(frame))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(cues.read_bytes(), CUES)
            self.assertTrue((self.out / "report.json").is_file())
            self.assertIn(f"strip-{frame:05}.png", (self.out / "index.html").read_text(encoding="utf8"))
