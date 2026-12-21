#!/usr/bin/env python3
"""Regression check: the "Antialiasing" setting (the game's ANTIALIAS render
state, full-scene MSAA of the back buffer in SwARc) antialiases the edges of
the scene and nothing else.

Loads the quicksave before the village gate with Antialiasing 0 and 2, at the
same moment each. With it on: the scene differs at its edges (some pixels, but
only a few percent of the scene) and the text of the message panel is as sharp
as without (all but a few of its pixels within 8 of the other run's). Uses the frozen set of
check_village.py (see check_shadows.py); skipped (exit 0) when it is missing.
~40 s.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_shadows as cs  # noqa: E402
import tempfile, shutil  # noqa: E402

TEXT = (420, 40, 720, 100)  # the quest messages over the top panel


def main():
    if not os.path.isdir(os.path.join(cs.FROZEN, "saveq")):
        print(f"SKIP: no frozen save at {cs.FROZEN}")
        return
    td = tempfile.mkdtemp(prefix="ei_aa_")
    try:
        off = cs.run(td, "off", dict(antialiasing=0), {})
        on = cs.run(td, "on", dict(antialiasing=2), {})

        def rgb(img, x, y):
            b, o, w, h, bpp, stride, topdown = img
            i = o + (y if topdown else h - 1 - y) * stride + x * bpp
            return b[i], b[i + 1], b[i + 2]

        changed = total = 0
        for y in range(cs.SCENE[1], cs.SCENE[3], 2):
            for x in range(cs.SCENE[0], cs.SCENE[2], 2):
                if cs.inside(x, y, cs.HERO) or cs.inside(x, y, cs.PORTRAIT):
                    continue
                total += 1
                changed += max(abs(a - b) for a, b in zip(rgb(off, x, y), rgb(on, x, y))) > 24
        text = sum(max(abs(a - b) for a, b in zip(rgb(off, x, y), rgb(on, x, y))) > 8
                   for y in range(TEXT[1], TEXT[3]) for x in range(TEXT[0], TEXT[2]))
        print(f"antialiasing changes {changed} of {total} sampled scene pixels; "
              f"{text} of the text's {(TEXT[2] - TEXT[0]) * (TEXT[3] - TEXT[1])} pixels differ")
        # Geometry ends exactly at the screen's left and top edge: no line of
        # the background may show there.
        b, o, w, h = off[:4]
        border = [(0, y) for y in range(0, h, 2)] + [(x, 0) for x in range(0, w, 2)]
        line = sum(max(abs(a - b) for a, b in zip(rgb(off, x, y), rgb(on, x, y))) > 24 for x, y in border)
        print(f"{line} of {len(border)} sampled pixels of the left and top edge differ")
        if line > len(border) * 0.1:
            raise SystemExit("FAIL: the background shows along the screen's edge")
        if changed < total * 0.002:
            raise SystemExit("FAIL: the setting changes (almost) no edge pixels")
        if changed > total * 0.15:
            raise SystemExit("FAIL: the setting changes far more than edges")
        if text > 40:  # the panel is translucent: the scene's edges behind show
            raise SystemExit("FAIL: the UI text changed")
        print("OK: antialiasing smooths the scene's edges and leaves the text alone")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
