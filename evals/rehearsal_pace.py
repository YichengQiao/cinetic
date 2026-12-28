"""Optional offline check. Run python evals/rehearsal_pace.py with Playwright, Chrome, FFmpeg and ffprobe."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

REVIEW = Path(__file__).resolve().parents[1] / "skills/cinetic-studio/scripts/review.py"
MIXED = "用 AI Agent 把一句话变成影片"
COPY = [MIXED, MIXED, "你的剪辑代理可以把一句话变成影片", "か\u3099", "辻\U000e0100", "辻\U000e0100町"]
STARTS = [2, 33, 64, 95, 126, 157]


def plan(folder, name, durations):
    rows = [{"frame": i * 30, "kind": "product", "label": "Title", "line": text,
             "readable": start, "read_until": start + hold}
            for i, (text, start, hold) in enumerate(zip(COPY, STARTS, durations))]
    (folder / name).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


def check(page, movie, short):
    rows = page.locator("#list button" if movie else "#lines .jump")
    assert rows.count() == len(COPY)
    for i, (text, first) in enumerate(zip(COPY, STARTS)):
        row = rows.nth(i)
        assert row.locator("span" if movie else "b").first.text_content() == text
        note = row.locator(".pace")
        if i in (short, 2, 5):
            assert note.is_visible(), (movie, short, i)
            assert note.text_content() == ("Review reading pace" if i == short else "Pace not assessed · Check timing")
            assert note.get_attribute("title") == row.get_attribute("aria-description")
            assert ("on mute" if i == short else "visible interval") in note.get_attribute("title")
            note.click()
        else:
            assert note.count() == 0 and row.get_attribute("aria-description") is None
            row.click()
        assert page.evaluate("cur" if movie else "pos") == first


def exercise(root, channel):
    plan(root, "a.json", [30, 180, 30, 30, 30, 30])
    plan(root, "b.json", [180, 30, 150, 30, 30, 30])
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=60:d=4",
                    "-c:v", "libx264", "-colorspace", "bt709", "-color_primaries", "bt709",
                    "-color_trc", "bt709", "film.mp4"], cwd=root, check=True)

    def render(mode, *args):
        subprocess.run([sys.executable, str(REVIEW), *args, "--html", "--out", mode],
                       cwd=root, check=True, stdout=subprocess.DEVNULL)

    render("plan", "--plan", "a.json", "--plan", "b.json", "--fps", "60", "--seconds", "4")
    for cut in ("a", "b"):
        render(cut, "film.mp4", "--silent", "--edit", cut + ".json", "--launch")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=channel)
        page = browser.new_page(offline=True, viewport={"width": 390, "height": 844})
        page.goto((root / "plan/index.html").as_uri())
        for index in (0, 1, 0):
            page.locator("#name").select_option(index=index)
            check(page, False, index)
        for i, cut in enumerate(("a", "b")):
            page.goto((root / cut / "index.html").as_uri())
            page.locator("#script").click()
            page.locator("#solo").click()
            check(page, True, i)
            page.locator("#edit").click()
            assert page.locator("#list .pace").count() == 0
            page.locator("#script").click()
            check(page, True, i)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default="chrome", help="Installed Chromium channel, e.g. msedge.")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        exercise(Path(directory), args.channel)
    print("Reading prompts followed the selected cut, line and first readable frame.")
