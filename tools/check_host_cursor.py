#!/usr/bin/env python3
"""Regression check: the game's pointer is shown by the host (OS) cursor.

The game draws its cursor into its own frame in a 25 Hz routine, which lags
the mouse; with EVILISLANDS_HOST_CURSOR=1 (automated runs keep the game's
own cursor by default) the host cursor takes over:
  - the log reports the host cursor switching on and a 32x32 game-pixel shape;
  - the cursor image handed to the OS (EVILISLANDS_HOST_CURSOR_DUMP) is the
    game's gold arrow: 8-60% of the image opaque, tip at the top left;
  - the frame no longer contains the game's own cursor at the pointer.
A control run with EVILISLANDS_HOST_CURSOR=0 must still draw it there
(check_cursor.py covers its exact position).
"""
import glob
import os
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_cursor import BUILD, ROOT, cursor_box  # noqa: E402


def run(td, name, host_cursor):
    out = os.path.join(td, name)
    os.makedirs(os.path.join(out, "data"))
    inp = os.path.join(out, "input.txt")
    with open(inp, "w") as f:
        f.write("3.0 pointer 250 30\n")
    env = dict(os.environ, XDG_DATA_HOME=os.path.join(out, "data"),
               EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_SHOT_EVERY="30",
               EVILISLANDS_SHOT_FROM="1", EVILISLANDS_SHOT_DIR=out,
               EVILISLANDS_TEST_INPUT=inp, EVILISLANDS_HOST_CURSOR=host_cursor,
               EVILISLANDS_HOST_CURSOR_LOG="1", EVILISLANDS_HOST_CURSOR_DUMP=out)
    log = open(os.path.join(out, "log.txt"), "w")
    try:
        subprocess.run([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                       cwd=BUILD, env=env, stdout=log, stderr=log, timeout=7, check=False)
    except subprocess.TimeoutExpired:
        pass
    log.close()
    shots = sorted(glob.glob(os.path.join(out, "frame_*.bmp")))
    if not shots:
        raise SystemExit(f"FAIL ({name}): no screenshots captured\n" + open(os.path.join(out, "log.txt"), errors="replace").read()[-1200:])
    return out, shots[-1], open(os.path.join(out, "log.txt"), errors="replace").read()


def software_cursor(shot):
    # pointer (250,30) is guest pixel (500,60) on a 2x display, (250,30) on 1x
    return cursor_box(shot, (470, 30, 560, 110)) or cursor_box(shot, (220, 0, 310, 80))


def opaque_box(bmp):
    b = open(bmp, "rb").read()
    off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18)
    bpp = struct.unpack_from("<H", b, 28)[0]
    stride = ((w * bpp + 31) // 32) * 4
    n, xs, ys = 0, [], []
    for y in range(abs(h)):
        ry = y if h < 0 else abs(h) - 1 - y
        for x in range(w):
            if b[off + ry * stride + x * (bpp // 8) + 3] > 128:
                n += 1
                xs.append(x)
                ys.append(y)
    return n, (min(xs), min(ys), max(xs), max(ys)) if n else None, (w, abs(h))


def main():
    td = tempfile.mkdtemp(prefix="ei_hostcursor_")
    try:
        out, shot, log = run(td, "host", "1")
        if "hostcursor: on" not in log:
            raise SystemExit("FAIL: host cursor never switched on\n" + log[-1500:])
        if "shape 32x32 game px" not in log:
            raise SystemExit("FAIL: no 32x32 cursor shape in the log")
        dumps = sorted(glob.glob(os.path.join(out, "hostcursor_*.bmp")))
        if not dumps:
            raise SystemExit("FAIL: no cursor image was handed to the host")
        n, box, size = opaque_box(dumps[0])
        print(f"first host cursor image {size}: {n} opaque px, box {box}")
        area = size[0] * size[1]
        if not (0.08 * area < n < 0.6 * area) or box[0] > 2 or box[1] > 2:
            raise SystemExit("FAIL: host cursor image is not the game's arrow")
        if software_cursor(shot):
            raise SystemExit(f"FAIL: the game still draws its own cursor ({software_cursor(shot)})")
        _, shot2, log2 = run(td, "soft", "0")
        if "hostcursor: on" in log2 or not software_cursor(shot2):
            raise SystemExit("FAIL: with the host cursor off the game must draw its own")
        print("OK: host cursor shown, the game's own cursor suppressed (and drawn when off)")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
