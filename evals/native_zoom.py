"""Reproduce #40 on Studio 3.1 and check the final frame of a zoom into a glyph."""
import hashlib
import importlib.util
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import skia as sk
import uharfbuzz as hb

from native_outlines import BASE, REVS, font, inspect_native

STUDIO = "07e41b240ad41e3831732b2257e491882b6c4ef3"
HEADS = {n: REVS[n] for n in (21, 28, 43)}
SOURCE = "skills/cinetic-studio/scripts/lettering.py"
SIZES = [(1920, 1080), (1080, 1080), (1080, 1920)]


def lettering(root, revision):
    # Apply only the proposed lettering changes to the same 3.1 implementation.
    path = root / "lettering.py"
    path.write_bytes(subprocess.check_output(["git", "show", f"{STUDIO}:{SOURCE}"]))
    if revision != STUDIO:
        patch = subprocess.check_output(["git", "diff", BASE, revision, "--", SOURCE])
        subprocess.run(["git", "apply", "--no-index", "-p4", "-"], input=patch, cwd=root, check=True)
    spec = importlib.util.spec_from_file_location("lettering", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def raster(path, size, crop=None):
    w, h = size
    surface = sk.Surface(w, h)
    canvas = surface.getCanvas()
    canvas.clear(0)
    if crop:
        scale = crop.cover(w, h)
        canvas.translate(w / 2, h / 2)
        canvas.scale(scale, scale)
        canvas.translate(-crop.center[0], -crop.center[1])
    canvas.drawPath(path, sk.Paint(AntiAlias=True, Color=0xFFFFFFFF))
    return surface.makeImageSnapshot().toarray()[:, :, 3]


def check(lt, face, text, target, occurrence, axes):
    line = lt.shape(face, text, axes=axes, tracking=-.012)
    run = line.place(80, 540, 540, align=.5, center_ink=True)
    actual = [c.start for c in run.clusters]
    expected = [i for i, ch in enumerate(text) if not ch.isspace()]
    print(f"  {text!r} {target!r} starts={actual} expected={expected}")
    for w, h in SIZES:
        try:
            digest = check_size(lt, face, line, text, target, occurrence, axes, w, h)
            assert actual == expected, "source offsets changed"
        except (AssertionError, ValueError) as exc:
            print(f"  {w}x{h} failed: {exc}")
            continue
        yield (text, target, occurrence, w, h), digest


def same_shape(path, other):
    return path.isInterpolatable(other) and np.allclose(
        [tuple(path.getPoint(i)) for i in range(path.countPoints())],
        [tuple(other.getPoint(i)) for i in range(other.countPoints())], atol=.002, rtol=0)


def check_size(lt, face, line, text, target, occurrence, axes, w, h):
    placed = line.place(80, w / 2, h / 2, align=.5, center_ink=True)
    glyph = placed.select(target, occurrence)
    assert glyph.start == text.rindex(target)
    reference = lt.shape(face, target, axes=axes).place(80, glyph.left, glyph.baseline)
    if not same_shape(glyph.path, reference.path):
        for ch in dict.fromkeys(text.replace(" ", "")):
            candidate = lt.shape(face, ch, axes=axes).place(80, glyph.left, glyph.baseline)
            if same_shape(glyph.path, candidate.path):
                raise AssertionError(f"selected {target!r}, got the outline for {ch!r}")
        raise AssertionError("unexpected outline")
    crop = lt.ink_window(glyph.path, aspect=w / h)
    alpha = raster(glyph.path, (w, h), crop)
    holes = np.count_nonzero(alpha != 255)
    assert holes == 0, f"{w}x{h} {holes} partially covered pixels"
    return hashlib.sha256(raster(placed.path, (w, h)).tobytes()).hexdigest()


def main():
    print(platform.system(), platform.machine(), platform.mac_ver()[0], platform.python_version(), sk.__version__, hb.__version__)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        fonts = Path(sys.argv[1]) if len(sys.argv) > 1 else root
        arial = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/System/Library/Fonts/Supplemental/Arial.ttf")
        kr, tc = font(fonts, "Pretendard-Medium.otf"), font(fonts, "NotoSansTC.ttf")
        samples = [(arial, "A B A", "A", 1, None),
                   (kr, "달 모양은 왜 바뀔까", "까", 0, None),
                   (tc, "一鍵 AI 成片", "片", 0, {"wght": 500}),
                   (tc, "一鍵 AI 成片", "A", 0, {"wght": 500}),
                   (tc, "剪輯 AI 剪輯", "剪", 1, {"wght": 500})]
        for face, text in dict.fromkeys((s[0], s[1]) for s in samples):
            inspect_native(face, text)
        results = {}
        for name, rev in [("main", STUDIO), *HEADS.items()]:
            print("revision", name, rev)
            lt = lettering(root, rev)
            frames = {}
            for sample in samples:
                frames.update(check(lt, *sample))
            print(f"  full coverage and correct offsets: {len(frames)}/{len(samples) * len(SIZES)}")
            results[name] = frames
        assert len(results[21]) == len(samples) * len(SIZES)
        assert results[21] == results[28] == results[43]
        for sample, hashes in results["main"].items():
            assert hashes == results[21][sample]
        print("All three proposals have identical title pixels and fill every viewport.")


if __name__ == "__main__":
    main()
