#!/usr/bin/env python3
"""Regression check: GDI text (Polish menu) is rasterised onto the UI panel."""
import os
import shutil
import struct
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))


def bright_pixels(path, box):
    b = open(path, "rb").read()
    off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18)
    bpp = struct.unpack_from("<H", b, 28)[0]
    stride = ((w * bpp + 31) // 32) * 4
    topdown, H = h < 0, abs(h)
    l, t, r, bo = box
    n = 0
    for y in range(t, min(bo, H)):
        row_y = y if topdown else H - 1 - y
        row = off + row_y * stride
        for x in range(l, min(r, w)):
            i = row + x * (bpp // 8)
            if max(b[i], b[i + 1], b[i + 2]) > 100:
                n += 1
    return n


def text_pixels(path, box):
    b = open(path, "rb").read()
    off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18)
    bpp = struct.unpack_from("<H", b, 28)[0]
    stride = ((w * bpp + 31) // 32) * 4
    topdown, H = h < 0, abs(h)
    l, t, r, bo = box
    n = 0
    for y in range(t, min(bo, H)):
        row_y = y if topdown else H - 1 - y
        row = off + row_y * stride
        for x in range(l, min(r, w)):
            i = row + x * (bpp // 8)
            bb, gg, rr = b[i], b[i + 1], b[i + 2]
            if rr > 170 and gg > 140 and bb < 200 and rr - bb > 25:
                n += 1
    return n


def main():
    td = tempfile.mkdtemp(prefix="ei_gdi_")
    try:
        shots = os.path.join(td, "shots")
        os.mkdir(shots)
        inp = os.path.join(td, "input.txt")
        with open(inp, "w") as f:
            f.write("2.0 pointer 205 97\n2.2 click left 0.6\n")
        env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
                   EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_VSYNC="1",
                   EVILISLANDS_SHOT_EVERY="15", EVILISLANDS_SHOT_FROM="1",
                   EVILISLANDS_SHOT_DIR=shots, EVILISLANDS_TEST_INPUT=inp)
        try:
            subprocess.run([os.path.join(BUILD, "evilislands"),
                            os.path.join(ROOT, "original")],
                           cwd=BUILD, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=8, check=False)
        except subprocess.TimeoutExpired:
            pass
        files = sorted(f for f in os.listdir(shots) if f.startswith("frame_"))
        if not files:
            raise SystemExit("FAIL: no screenshots captured")
        title_box = (320, 175, 480, 210)   # "Poziom trudności"
        label_box = (380, 210, 460, 270)   # "Łatwy" / "Trudny"
        for name in reversed(files):
            path = os.path.join(shots, name)
            v = bright_pixels(path, (263, 408, 338, 458))
            x = bright_pixels(path, (463, 408, 538, 458))
            if (text_pixels(path, title_box) > 60 and text_pixels(path, label_box) > 60
                    and v > 200 and x > 200):
                print(f"OK: GDI text and panel buttons rendered in {name}")
                return
        raise SystemExit("FAIL: no screenshot shows the difficulty text and buttons")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
