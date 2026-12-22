"""Check #25 with local fonts. Supply a medium-weight face for each script.

python evals/phrase_motion.py NotoSansTC.ttf YuGothM.ttc LeelawUI.ttf
"""

from pathlib import Path
import sys

import numpy as np
import skia as sk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/cinetic-studio/scripts"))
import kinetic as kt


# The Japanese dakuten is deliberately separate. The Thai cluster at 2 carries two marks.
CASES = (
    (("一句話，", "變成", "一部片。"), "說個故事。", (), {"wght": 500}),
    (("ことは\u3099を", "映像に", "変える。"), "届ける。", (3,), None),
    (("เปลี่ยน", "ข้อความ", "เป็นวิดีโอ"), "ความคิดเป็นภาพ", (3, 4, 8, 16, 19, 21), None),
)


def expect_cluster_error(operation, *args, **kwargs):
    try:
        operation(*args, **kwargs)
    except ValueError as error:
        if "cluster" not in str(error):
            raise
    else:
        raise AssertionError(f"{operation.__name__} accepted a split cluster")


def check(font, case, frame):
    groups, ending, splits, axes = case
    prefix, full = groups[0], "".join(groups)
    lines = [prefix, full, prefix + ending]
    options = dict(frame=frame, size=72, axes=axes)
    runs = kt.alternates(font, lines, prefix=prefix, **options)
    assert len({(run.left, run.baseline) for run in runs}) == 1
    for i in splits:
        expect_cluster_error(kt.Phrase, runs[1], [full[:i], full[i:]])
        expect_cluster_error(kt.alternates, font, [full, full + "1"], prefix=full[:i], **options)

    surface = sk.Surface(*frame)
    canvas = surface.getCanvas()
    for run, parts in zip(runs, [(prefix,), groups, (prefix, ending)], strict=True):
        phrase = kt.Phrase(run, parts)
        assert tuple(p.text for p in phrase.parts) == parts
        assert phrase.parts[0].path == runs[0].path
        rebuilt = sk.Path()
        for part in phrase.parts:
            assert run.text[part.start:part.start + len(part.text)] == part.text
            rebuilt.addPath(part.path)
        assert rebuilt == run.path
        starts = tuple(range(0, 6 * len(parts), 6))
        for tick in range(30):
            visible = phrase.read(tick, starts, half=2, offset=(0, 12))
            assert len(visible) == sum(tick >= t for t in starts)
            assert visible[0].ink.path == runs[0].path and visible[0].dx == 0
            if tick >= 14:
                assert visible[0].box == runs[0].ink
        canvas.clear(0)
        for word in phrase.at(30, starts, duration=8, lead=2):
            assert word.phase == 1 and abs(word.dx) < 1e-5
            word.draw(canvas, 0xFFFFFFFF)
        actual = surface.makeImageSnapshot().toarray()[:, :, 3].copy()
        canvas.clear(0)
        canvas.drawPath(run.path, sk.Paint(AntiAlias=True, Color=0xFFFFFFFF))
        reference = surface.makeImageSnapshot().toarray()[:, :, 3]
        assert reference.any()
        error = np.abs(reference.astype(np.int16) - actual).mean()
        assert error < .1, (frame, parts, error)
    print(font.name, frame, [p.start for p in kt.Phrase(runs[1], groups).parts], "OK")


if __name__ == "__main__":
    for path, case in zip(sys.argv[1:], CASES, strict=True):
        for dimensions in ((1280, 720), (720, 1280), (720, 720)):
            check(Path(path), case, dimensions)
