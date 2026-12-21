#!/usr/bin/env python3
"""Regression check: videocolordepthinbits=32 looks like 16.

Loads the quicksave before the village gate at 16 and at 32 bits and compares
the panels the game draws in software: the character portrait (top left), the
message panel (top centre) and the minimap. At 32 bits they used to come out
black (a source colour key was compared with the whole 32-bit pixel, whose
unused byte is 0xFF). The host cursor, which reads the game's cursor strip,
must hand the OS the gold arrow at 32 bits too. The loading screens (Bink
movies drawn straight to the screen) must look the same as well: they came out
purple and half as wide, written as 16-bit pixels.

Works in a temp data dir. Uses the frozen set of check_village.py,
<data dir>/checks/village; skipped (exit 0) when it is missing.
EI_COLOR32_KEEP=<dir> keeps the screenshots. ~40 s.
"""
import glob
import os
import shutil
import struct
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_shadows as cs  # noqa: E402
from check_scene_render import load  # noqa: E402

PANELS = {"portrait": (40, 40, 290, 270), "messages": (300, 30, 980, 130), "minimap": (1000, 40, 1230, 200)}


def region(img, box):
    b, off, w, h, bpp, stride, td = img
    out = []
    for y in range(box[1], box[3], 2):
        row = off + (y if td else h - 1 - y) * stride
        for x in range(box[0], box[2], 2):
            out.append(tuple(b[row + x * bpp:row + x * bpp + 3]))
    return out


def check_loading(td):
    """Every loading image at 32 bits looks like one of those at 16 (which
    ones are caught depends on the loading times)."""
    small = {}
    for d in ("d16", "d32"):
        small[d] = []
        for f in sorted(glob.glob(os.path.join(td, d, "shots", "front_*.bmp"))):
            b, off, w, h, bpp, stride, down = load(f)
            p = [tuple(b[off + (y if down else h - 1 - y) * stride + x * bpp:][:3])
                 for y in range(5, h, 20) for x in range(5, w, 20)]
            if sum(max(q) > 24 for q in p) > len(p) * 0.1:  # not the black before a movie
                small[d].append(p)
    n16, n32 = len(small["d16"]), len(small["d32"])
    if min(n16, n32) < 5:
        raise SystemExit(f"FAIL: too few loading images ({n16} at 16 bits, {n32} at 32)")
    worst = 0
    for p in small["d32"]:
        worst = max(worst, min(sum(max(abs(x - y) for x, y in zip(u, v)) > 24 for u, v in zip(p, q)) / len(p)
                               for q in small["d16"]))
    print(f"loading screens: {n32} images, at most {worst:.1%} of one's pixels differ from its 16-bit one")
    if worst > 0.05:
        raise SystemExit("FAIL: the loading screens at 32 bits differ from 16")


def main():
    if not os.path.isdir(os.path.join(cs.FROZEN, "saveq")):
        print(f"SKIP: no frozen save at {cs.FROZEN}")
        return
    td = tempfile.mkdtemp(prefix="ei_color32_")
    try:
        dump = os.path.join(td, "cursor")
        os.mkdir(dump)
        front = {"EVILISLANDS_SHOT_EVERY": "1000000"}  # only the direct-to-screen images
        a = cs.run(td, "d16", dict(videocolordepthinbits=16), front)
        b = cs.run(td, "d32", dict(videocolordepthinbits=32), {
            **front,
            "EVILISLANDS_HOST_CURSOR": "1", "EVILISLANDS_HOST_CURSOR_DUMP": dump})
        for name, box in PANELS.items():
            p, q = region(a, box), region(b, box)
            far = sum(max(abs(x - y) for x, y in zip(u, v)) > 48 for u, v in zip(p, q))
            dark = sum(max(v) < 12 for v in q) / len(q)
            dark16 = sum(max(u) < 12 for u in p) / len(p)
            print(f"{name}: {far} of {len(p)} sampled pixels differ, dark {dark:.2f} (16 bit {dark16:.2f})")
            if far > len(p) * 0.25 or dark > dark16 + 0.15:
                raise SystemExit(f"FAIL: the {name} at 32 bits differs from 16")
        check_loading(td)
        dumps = sorted(glob.glob(os.path.join(dump, "hostcursor_*.bmp")))
        if not dumps:
            raise SystemExit("FAIL: no host cursor image at 32 bits")
        from check_host_cursor import opaque_box
        n, box, size = opaque_box(dumps[0])
        print(f"host cursor image {size}: {n} opaque px, box {box}")
        if not (0.08 * size[0] * size[1] < n < 0.6 * size[0] * size[1]) or box[0] > 2 or box[1] > 2:
            raise SystemExit("FAIL: the host cursor at 32 bits is not the game's arrow")
        print("OK: 32-bit colour looks like 16-bit")
    finally:
        keep = os.environ.get("EI_COLOR32_KEEP")
        if keep:
            shutil.copytree(td, keep, dirs_exist_ok=True)
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
