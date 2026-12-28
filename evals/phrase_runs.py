"""Time an English product name and two adjacent Thai words on one baseline.

Works with the stock Studio lettering.py. Run from the repo root with a
regular or medium local font covering both scripts, e.g.

    python evals/phrase_runs.py LEELAWAD.TTF

Use complete, left-to-right runs. This example knows the two words in
advance. It does not find word boundaries, reorder text or pick fonts.
"""

from pathlib import Path
import sys

import numpy as np
import skia as sk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/cinetic-studio/scripts"))
import lettering as lt


def layout(font, groups, frame, size=101, tracking=-.027):
    """Shape the Thai copy together so its marks keep their context."""
    brand, first, second = groups
    width, height = frame
    px = size * min(frame) / 1080
    latin = lt.shape(font, brand, tracking=tracking)
    thai = lt.shape(font, first + second, tracking=tracking)
    step = latin.width(px) + tracking * px

    # Center the union of the ink, then place both runs on the same baseline.
    a = latin.place(px, 0, 0).ink
    b = thai.place(px, step, 0).ink
    x = (width - min(a[0], b[0]) - max(a[2], b[2])) / 2
    y = (height - min(a[1], b[1]) - max(a[3], b[3])) / 2
    name = latin.place(px, x, y)
    copy = thai.place(px, x + step, y)
    tail = copy.select(second, first.count(second))
    if tail.start != len(first):
        raise ValueError("Ambiguous word boundary in this example.")
    return name, copy.select(first), tail


def draw(canvas, parts, frame, starts=(4, 23, 41)):
    paint = sk.Paint(AntiAlias=True, Color=0xFFFFFFFF)
    for part, start in zip(parts, starts, strict=True):
        if frame >= start:
            canvas.drawPath(part.path, paint)


def check(font, groups, frame):
    width, height = frame
    parts = layout(font, groups, frame)
    assert tuple(p.text for p in parts) == groups
    assert len({p.baseline for p in parts}) == 1
    assert all(p.fits((.09 * width, .09 * height, .91 * width, .91 * height)) for p in parts)
    # Compare the Thai outlines at their final positions with the intact Thai run.
    px = 101 * min(frame) / 1080
    ref = lt.shape(font, "".join(groups[1:]), tracking=-.027)
    whole = ref.place(px, parts[1].left, parts[1].baseline)
    joined = sk.Path()
    for word in parts[1:]:
        joined.addPath(word.path)
    assert joined == whole.path

    surface = sk.Surface(width, height)
    canvas = surface.getCanvas()

    def mask(f):
        canvas.clear(0)
        draw(canvas, parts, f)
        return surface.makeImageSnapshot().toarray()[:, :, 3].copy()

    previous = mask(3)
    assert not previous.any()
    for start in (4, 23, 41):
        assert np.array_equal(previous, mask(start - 1))
        current = mask(start)
        assert np.any(current > previous)
        assert np.all(current >= previous)
        previous = current
    assert np.array_equal(previous, mask(149))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Supply a local font covering Latin and Thai.")
    for file in sys.argv[1:]:
        for groups in (("AI", "เร็ว", "ขึ้น"), ("AI", "น้ำ", "หนึ่ง"), ("AI", "ไทย", "ไทย")):
            for frame in ((1920, 1080), (1080, 1920), (1080, 1080)):
                check(Path(file), groups, frame)
        # A single HarfBuzz buffer takes its script from the initial Latin text.
        together = lt.shape(file, "AIน้ำหนึ่ง", tracking=-.027).place(101, 0, 0).select("น้ำ")
        separate = layout(file, ("AI", "น้ำ", "หนึ่ง"), (1920, 1080))[1]
        heights = [round(p.baseline - p.ink[1], 2) for p in (together, separate)]
        print(Path(file).name, "passed. Ink above baseline in px (one run, two runs):", heights)
