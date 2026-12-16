#!/usr/bin/env python3
"""Regression check: game's software cursor stays under the host pointer."""
import os
import shutil
import struct
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cursor_box(path):
    b = open(path, "rb").read()
    off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18)
    bpp = struct.unpack_from("<H", b, 28)[0]
    stride = ((w * bpp + 31) // 32) * 4
    topdown, H = h < 0, abs(h)
    xs, ys = [], []
    for r in range(H):
        row = off + r * stride
        y = r if topdown else H - 1 - r
        for x in range(w):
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
            f.write("3.0 pointer 200 150\n")
        env = dict(os.environ, EVILISLANDS_BACKGROUND="1", EVILISLANDS_SHOT_EVERY="30",
                   EVILISLANDS_SHOT_FROM="1", EVILISLANDS_SHOT_DIR=td,
                   EVILISLANDS_TEST_INPUT=inp)
        try:
            subprocess.run([os.path.join(ROOT, "build", "evilislands"),
                            os.path.join(ROOT, "original")], cwd=os.path.join(ROOT, "build"),
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=6, check=False)
        except subprocess.TimeoutExpired:
            pass
        shots = sorted(f for f in os.listdir(td) if f.endswith(".bmp"))
        if not shots:
            raise SystemExit("FAIL: no screenshots captured")
        box = cursor_box(os.path.join(td, shots[-1]))
        if not box:
            raise SystemExit("FAIL: cursor not found in last frame")
        x, y = box[0], box[1]
        # pointer (200,150) maps to guest pixel (400,300) on a 2x Retina
        # window, or (200,150) on a 1x display.
        if not ((abs(x - 400) <= 3 and abs(y - 300) <= 3) or
                (abs(x - 200) <= 3 and abs(y - 150) <= 3)):
            raise SystemExit(f"FAIL: cursor at {x},{y}, expected under pointer (box {box})")
        print(f"OK: cursor at {x},{y} under pointer (box {box})")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
