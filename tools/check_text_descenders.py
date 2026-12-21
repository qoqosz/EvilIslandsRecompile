#!/usr/bin/env python3
"""Regression check: GDI text is not clipped below the baseline.

The game sizes each text line's rect from lfHeight (the em), shorter than the
font's cell, so clipping to the rect cut off the descenders of y, j, p, g and
the Polish ogonek. Opens the tutorial box (long left-aligned paragraphs, a few
descenders on nearly every line) at 800x600 and 1280x800 and asserts that the
rows just below each baseline carry ink.
"""
import glob
import os
import shutil
import struct
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))

# resolution -> (input script, text box x range, y range); pointer coordinates
# are window points (guest pixels / 2 on a Retina host, so scripts are per mode).
MODES = {
    "800x600": (["2.0 pointer 205 97", "2.2 click left 0.6",
                 "3.5 pointer 150 215", "3.7 click left 0.6", "4.8 key Escape 0.1"], (190, 640), (90, 420)),
    "1280x800": (["2.0 pointer 340 132", "2.2 click left 0.6",
                  "3.5 pointer 240 293", "3.7 click left 0.6", "4.8 key Escape 0.1"], (272, 1000), (120, 590)),
}


def row_ink(path, xs, ys):
    b = open(path, "rb").read()
    off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18)
    bpp = struct.unpack_from("<H", b, 28)[0]
    B, H = bpp // 8, abs(h)
    stride = ((w * bpp + 31) // 32) * 4
    out = []
    for y in range(*ys):
        row = off + (y if h < 0 else H - 1 - y) * stride
        n = 0
        for x in range(*xs):
            i = row + x * B
            r, g, bl = b[i + 2], b[i + 1], b[i]
            if r > 200 and g > 190 and 120 < bl < 230:  # cream tutorial text
                n += 1
        out.append(n)
    return out


def descender_lines(ink):
    """(lines, lines with ink 3-4 rows below the baseline)."""
    peak = max(ink) if ink else 0
    lines = with_desc = 0
    for y in range(len(ink) - 6):
        if ink[y] >= 0.45 * peak and ink[y + 1] < 0.35 * ink[y]:
            lines += 1
            if ink[y + 3] + ink[y + 4] >= 0.06 * ink[y]:
                with_desc += 1
    return lines, with_desc


def run(res, script, td):
    shots = os.path.join(td, "shots")
    os.mkdir(shots)
    inp = os.path.join(td, "input.txt")
    with open(inp, "w") as f:
        f.write("\n".join(script) + "\n")
    env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
               EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_VSYNC="1",
               EVILISLANDS_RESOLUTION=res, EVILISLANDS_SHOT_EVERY="30",
               EVILISLANDS_SHOT_FROM="1", EVILISLANDS_SHOT_DIR=shots,
               EVILISLANDS_TEST_INPUT=inp)
    try:
        subprocess.run([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                       cwd=BUILD, env=env, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=22, check=False)
    except subprocess.TimeoutExpired:
        pass
    return sorted(glob.glob(os.path.join(shots, "frame_*.bmp")))


def main():
    for res, (script, xs, ys) in MODES.items():
        td = tempfile.mkdtemp(prefix="ei_desc_")
        try:
            best = (0, 0)
            for p in run(res, script, td):
                lines, ok = descender_lines(row_ink(p, xs, ys))
                if lines >= 8 and ok > best[1]:
                    best = (lines, ok)
            if best[0] < 8:
                raise SystemExit(f"FAIL {res}: tutorial text lines not found")
            if best[1] < 0.7 * best[0]:
                raise SystemExit(f"FAIL {res}: descenders clipped "
                                 f"({best[1]} of {best[0]} lines have ink below the baseline)")
            print(f"OK {res}: descenders present on {best[1]} of {best[0]} lines")
        finally:
            shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
