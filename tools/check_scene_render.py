#!/usr/bin/env python3
"""Regression check: terrain, HUD and options UI render after state blocks."""
import glob
import os
import shutil
import struct
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))


def load(path):
    b = open(path, "rb").read()
    off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18)
    bpp = struct.unpack_from("<H", b, 28)[0]
    stride = ((w * bpp + 31) // 32) * 4
    return b, off, w, abs(h), bpp // 8, stride, h < 0


def scan(path, box, step=2, pred=None):
    b, off, w, H, B, stride, td = load(path)
    l, t, r, bo = box
    n = 0
    for y in range(t, min(bo, H), step):
        row = off + (y if td else H - 1 - y) * stride
        for x in range(l, min(r, w), step):
            i = row + x * B
            bb, gg, rr = b[i], b[i + 1], b[i + 2]
            if pred(rr, gg, bb):
                n += 1
    return n


def clear_color(r, g, b):
    # Evil Islands' flat sky clear colour: (46,181,217).
    return abs(r - 46) < 8 and abs(g - 181) < 8 and abs(b - 217) < 8


def terrain(r, g, b):
    return g > 60 and g > r * 0.8 and g > b * 1.1 and not clear_color(r, g, b)


def bright(r, g, b):
    return max(r, g, b) > 100


def dark(r, g, b):
    return max(r, g, b) < 40


def run_game(td, input_lines, timeout, shot_every=30):
    shots = os.path.join(td, "shots")
    os.mkdir(shots)
    inp = os.path.join(td, "input.txt")
    with open(inp, "w") as f:
        f.write("\n".join(input_lines) + "\n")
    env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
               EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_VSYNC="1",
               EVILISLANDS_SHOT_EVERY=str(shot_every), EVILISLANDS_SHOT_FROM="1",
               EVILISLANDS_SHOT_DIR=shots, EVILISLANDS_TEST_INPUT=inp)
    try:
        subprocess.run([os.path.join(BUILD, "evilislands"),
                        os.path.join(ROOT, "original")],
                       cwd=BUILD, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        pass
    return sorted(glob.glob(os.path.join(shots, "frame_*.bmp")))


def main():
    td = tempfile.mkdtemp(prefix="ei_scene_")
    try:
        # Menu + difficulty + tutorial/gameplay.
        flow = run_game(td, [
            "2.0 pointer 205 97", "2.2 click left 0.6",
            "3.5 pointer 150 215", "3.7 click left 0.6",
            "4.8 key Escape 0.1",     # skip the intro movie
            "10.0 pointer 199 238", "10.2 click left 0.6",
        ], timeout=16)
        if not flow:
            raise SystemExit("FAIL: no flow screenshots captured")
        menu_ok = gameplay_ok = False
        for p in flow:
            c = scan(p, (0, 0, 800, 600), 2, clear_color)
            g = scan(p, (0, 0, 800, 600), 2, terrain)
            d = scan(p, (0, 0, 800, 600), 2, dark)
            if c <= 200 and g > 25000:
                menu_ok = True
            if c <= 200 and g > 20000 and d > 15000 and scan(p, (0, 0, 800, 600), 2, bright) > 3000:
                gameplay_ok = True
        if not menu_ok:
            raise SystemExit("FAIL: menu terrain is missing or has sky holes")
        if not gameplay_ok:
            raise SystemExit("FAIL: tutorial/gameplay scene terrain or HUD is missing")

        # Options panel controls after dismissing the tutorial tooltip (H).
        td2 = os.path.join(td, "opt")
        os.mkdir(td2)
        opt = run_game(td2, [
            "2.0 pointer 200 163", "2.2 click left 0.6",
            "3.5 pointer 20 20", "5.0 key H 0.2",
        ], timeout=10)
        if not opt:
            raise SystemExit("FAIL: no options screenshots captured")
        last = opt[-1]
        v = scan(last, (210, 515, 285, 575), 1, bright)
        x = scan(last, (505, 515, 585, 575), 1, bright)
        if v < 200 or x < 200:
            raise SystemExit(f"FAIL: options V/X buttons missing (V={v}, X={x})")
        print("OK: menu terrain, tutorial HUD/scene and options UI render")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
