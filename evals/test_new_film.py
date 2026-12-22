"""Exercise the scaffold CLI in an empty directory without running npm."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/cinetic/kit/scripts/new-film.mjs"


@unittest.skipUnless(shutil.which("node"), "requires Node.js")
class NewFilmTests(unittest.TestCase):
    def test_name_can_precede_or_follow_the_folder(self):
        for args in (["--name", "Demo Cut", "target"], ["target", "--name", "Demo Cut"]):
            with self.subTest(args=args), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                subprocess.run(["node", SCRIPT, *args, "--no-install"], cwd=root, check=True, capture_output=True)
                self.assertEqual(list(root.iterdir()), [root / "target"])
                package = json.loads((root / "target/package.json").read_bytes())
                self.assertEqual(package["name"], "demo-cut-film")

    def test_missing_name_or_folder_leaves_no_files(self):
        for args in (
            ["--no-install", "target", "--name"],
            ["target", "--name", "--no-install"],
            ["--name", "Demo", "--no-install"],
        ):
            with self.subTest(args=args), tempfile.TemporaryDirectory() as tmp:
                result = subprocess.run(["node", SCRIPT, *args], cwd=tmp, capture_output=True)
                self.assertEqual(result.returncode, 64, result.stderr)
                self.assertEqual(list(Path(tmp).iterdir()), [])
