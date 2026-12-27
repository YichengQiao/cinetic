"""Exercise review output collisions with a disposable silent movie."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REVIEW = Path(__file__).resolve().parents[1] / "skills/cinetic-studio/scripts/review.py"
sys.path.insert(0, str(REVIEW.parent))
from review import picture_sheets, player  # noqa: E402

CUES = b"frame,action\n0,Opening scene\n"
EDIT = b'[{"frame":0,"kind":"product","label":"Opening scene"}]'
JOIN = b'[{"frame":0,"kind":"product","label":"Cut","join":[0,1,3]}]'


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

    def test_picture_sheets_keeps_input_still(self):
        picture_sheets(self.root / "clip.mkv", self.out, 4, 4 / 3, [], 64, 1)
        still = self.out / "overview.png"
        before = still.read_bytes()
        with self.assertRaisesRegex(ValueError, "overwrite input"):
            picture_sheets(still, self.out, 1, 16 / 3, [], 64, 1)
        self.assertEqual(still.read_bytes(), before)

    def test_picture_sheets_checks_scan_before_writing_detail(self):
        movie = self.root / "clip.mkv"
        before = movie.read_bytes()
        scan = self.out / "scan-00001-8-8.png"
        try:
            scan.hardlink_to(movie)
        except OSError as error:
            self.skipTest(str(error))
        with self.assertRaisesRegex(ValueError, "overwrite input"):
            picture_sheets(movie, self.out, 4, 4 / 3, [], 64, 1, native=(64, 48, [(1, 8, 8)]))
        self.assertEqual(list(self.out.iterdir()), [scan])
        self.assertEqual(movie.read_bytes(), before)

    def test_player_keeps_linked_movie(self):
        movie = self.root / "clip.mkv"
        before = movie.read_bytes()
        try:
            (self.out / "index.html").hardlink_to(movie)
        except OSError as error:
            self.skipTest(str(error))
        with self.assertRaisesRegex(ValueError, "overwrite input"):
            player(movie, self.out, {"frames": 4, "fps": 10}, [0] * 4, [])
        self.assertEqual(movie.read_bytes(), before)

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

    def test_launch_join_sheet_alias(self):
        edit = self.root / "edit.json"
        edit.write_bytes(JOIN)
        try:
            (self.out / "join-01.png").hardlink_to(edit)
        except OSError as error:
            self.skipTest(str(error))
        self.assert_rejected("--launch", "--edit", edit)

    def test_launch_join_motion(self):
        edit = self.root / "edit.json"
        edit.write_bytes(JOIN)
        result = self.review("--launch", "--edit", edit)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((self.out / "report.json").read_text(encoding="utf8"))
        join = report["edit"]["joins"][0]
        self.assertEqual(join["contact_delta"], 0)
        self.assertIsNone(join["peak_frame"])
        self.assertTrue((self.out / "join-01.png").is_file())

    def test_invalid_frame_preserves_cues(self):
        cues = self.out / "delta.csv"
        cues.write_bytes(CUES)
        result = self.review("--cues", cues, "--frame", "99")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(cues.read_bytes(), CUES)

    def test_regenerate(self):
        cues = self.out / "cues.csv"
        cues.write_bytes(CUES)
        for _ in range(2):
            result = self.review("--cues", cues)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(cues.read_bytes(), CUES)
            self.assertTrue((self.out / "report.json").is_file())
