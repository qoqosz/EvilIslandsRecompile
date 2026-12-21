#!/usr/bin/env python3
"""Regression check: game's software cursor stays under the host pointer."""
import os
import shutil
import struct
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))


def cursor_box(path, window):
    b = open(path, "rb").read()
    off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18)
    bpp = struct.unpack_from("<H", b, 28)[0]
    stride = ((w * bpp + 31) // 32) * 4
    topdown, H = h < 0, abs(h)
    l, t, r, bot = window
    xs, ys = [], []
    for y in range(t, min(bot, H)):
        row_y = y if topdown else H - 1 - y
        row = off + row_y * stride
        for x in range(l, min(r, w)):
            i = row + x * (bpp // 8)
            bb, gg, rr = b[i], b[i + 1], b[i + 2]
            if rr > 180 and gg > 150 and bb < 90 and rr > gg:
                xs.append(x); ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def main():
    td = tempfile.mkdtemp(prefix="ei_cursor_")
    try:
        inp = os.path.join(td, "input.txt")
        with open(inp, "w") as f:
            f.write("3.0 pointer 250 30\n")
        env = dict(os.environ, EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_SHOT_EVERY="30",
                   EVILISLANDS_SHOT_FROM="1", EVILISLANDS_SHOT_DIR=td,
                   EVILISLANDS_TEST_INPUT=inp)
        try:
            subprocess.run([os.path.join(BUILD, "evilislands"),
                            os.path.join(ROOT, "original")], cwd=BUILD,
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=6, check=False)
        except subprocess.TimeoutExpired:
            pass
        shots = sorted(f for f in os.listdir(td) if f.startswith("frame_"))
        if not shots:
            raise SystemExit("FAIL: no screenshots captured")
        path = os.path.join(td, shots[-1])
        # pointer (250,30) maps to guest pixel (500,60) on a 2x Retina
        # window, or (250,30) on a 1x display; the arrow starts just past it.
        box = cursor_box(path, (470, 30, 560, 110))
        if not box:
            box = cursor_box(path, (220, 0, 310, 80))
        if not box:
            raise SystemExit("FAIL: cursor not found under pointer in last frame")
        x, y = box[0], box[1]
        guest = abs(x - 501) <= 4 and abs(y - 61) <= 4
        native = abs(x - 251) <= 4 and abs(y - 31) <= 4
        if not (guest or native):
            raise SystemExit(f"FAIL: cursor at {x},{y}, expected under pointer (box {box})")
        print(f"OK: cursor at {x},{y} under pointer (box {box})")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
