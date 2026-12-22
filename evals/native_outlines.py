"""Compare native Skia outline alignment on pinned Cinetic revisions. No backend mocks."""
from pathlib import Path
import hashlib
import importlib.util
import platform
import subprocess
import sys
import tempfile
import urllib.request

import skia as sk
import uharfbuzz as hb

BASE = "3f7836b6b7b49f09c4b9768d8930b1ca8004164b"
REVS = {
    21: "c3837e8bc2ed5643c9e6deae3f27bb0e2330638b",
    26: "df6e29d0667fd884c9659ff0a4f6aa15951a7651",
    27: "bcacf7d267acc6018473819d42389789ecc0c981",
    28: "b721dae750957a12ddb3baea363be7bf1665f61d",
    43: "8a21efddd4a095a4c93540fbacb4ecc1bcd18484",
}
FONTS = {
    "Pretendard-Medium.otf": (
        "https://raw.githubusercontent.com/orioncactus/pretendard/82b96cc92998eb1f5e60e40beb6d52cd136957a6/packages/pretendard/dist/public/static/Pretendard-Medium.otf",
        "d39e50e4bb52b4993b6a4eeb821a171254745bd824446af01e1f616b89fface0",
    ),
    "NotoSansTC.ttf": (
        "https://raw.githubusercontent.com/google/fonts/b950a7257470b900078f2bf3223823a8602de7e1/ofl/notosanstc/NotoSansTC%5Bwght%5D.ttf",
        "864727d210d54f2537bbe23b3a839436c3992af72de9322af5270897246bd44f",
    ),
}


def font(root, name):
    url, expected = FONTS[name]
    path = root / name
    if not path.exists():
        with urllib.request.urlopen(url, timeout=60) as response:
            path.write_bytes(response.read())
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    return path


def load(folder, revision, module, alias):
    source = f"{revision}:skills/cinetic-studio/scripts/{module}.py"
    path = folder / (alias + ".py")
    path.write_bytes(subprocess.check_output(["git", "show", source]))
    spec = importlib.util.spec_from_file_location(alias, path)
    obj = importlib.util.module_from_spec(spec)
    sys.modules[alias] = obj
    spec.loader.exec_module(obj)
    return obj


def starts(text):
    return [i for i, char in enumerate(text) if not char.isspace()]


def inspect_native(face, text):
    tf = sk.Typeface.MakeFromFile(str(face))
    f = sk.Font(tf, tf.getUnitsPerEm())
    ids = [f.unicharToGlyph(ord(c)) for c in text]
    assert 0 not in ids
    paths = f.getPaths(ids)
    blanks = [i for i, gid in enumerate(ids) if (p := f.getPath(gid)) is None or p.isEmpty()]
    print(f"{face.name} {text!r} glyphs={len(ids)} getPaths={len(paths)} empty={blanks}")


def check(lt, kt, groups, alternates, arial, korean, chinese):
    issues = []
    for face, text in [(arial, "Read the"), (arial, "A B A"),
                       (korean, "달 모양은 왜 바뀔까"), (chinese, "一鍵 AI 成片")]:
        line = lt.shape(face, text).place(88, 0, 100)
        indices = [c.start for c in line.clusters]
        print(f"  {face.name} {text!r} starts={indices}")
        if indices != starts(text):
            issues.append(text)
    try:
        readings = kt.alternates(arial, ["Read the", "Read the label", "Read the page", "Read the proof"],
                                 prefix="Read the", tracking=-.01)
        assert len({v.baseline for v in readings}) == 1
        assert all(v.select("Read the").path == readings[0].path for v in readings)
    except (ValueError, AssertionError) as exc:
        issues.append(f"Latin prefix {exc}")
    for dims in [(1920, 1080), (1080, 1920), (1080, 1080)]:
        opts = dict(frame=dims, axes={"wght": 500})
        for text, pieces, expected in [
            ("一句話，變成一部片。", ["一句話，", "變成", "一部片。"], [0, 4, 6]),
            ("一鍵 AI，AI 成片。", ["一鍵", "AI，", "AI", "成片。"], [0, 3, 6, 9]),
        ]:
            try:
                run = groups.title(chinese, text, **opts)
                parts = groups.Phrase(run, pieces).parts
                assert [p.start for p in parts] == expected
                assert [p.start for p in run.clusters] == starts(text)
                merged = sk.Path()
                for part in parts:
                    merged.addPath(part.path)
                assert merged == run.path
            except (ValueError, AssertionError) as exc:
                issues.append(f"{dims} {text} {exc}")
        try:
            variants = alternates.alternates(chinese, ["今天", "今天出發", "今天到達"], prefix="今天", **opts)
            assert len({(v.left, v.baseline) for v in variants}) == 1
            assert all(v.select("今天").path == variants[0].path for v in variants)
        except (ValueError, AssertionError) as exc:
            issues.append(f"{dims} CJK prefix {exc}")
    return issues


def main():
    print(platform.system(), platform.machine(), platform.mac_ver()[0], "Skia", sk.__version__, "HarfBuzz", hb.__version__)
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        where = Path(sys.argv[1]) if len(sys.argv) > 1 else tmp
        arial = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/System/Library/Fonts/Supplemental/Arial.ttf")
        kr, tc = font(where, "Pretendard-Medium.otf"), font(where, "NotoSansTC.ttf")
        for face, text in [(arial, "Read the"), (kr, "달 모양은 왜 바뀔까"), (tc, "一鍵 AI 成片")]:
            inspect_native(face, text)
        failures = []
        for name, rev in [("main", BASE), *[(str(i), REVS[i]) for i in (21, 28, 43)]]:
            print("lettering.py", name, rev)
            lt = load(tmp, rev, "lettering", "lettering")
            modules = [load(tmp, ref, "kinetic", key) for ref, key in
                       [(BASE, "kinetic"), (REVS[26], "phrase"), (REVS[27], "prefix")]]
            assert all(m.lt is lt for m in modules)
            issues = check(lt, *modules, arial, kr, tc)
            print("  mismatches", issues)
            if name != "main" and issues:
                failures.append(name)
        assert not failures, failures


if __name__ == "__main__":
    main()
