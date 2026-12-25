#!/usr/bin/env python3
"""Regression check: nothing is stretched on a wide screen (src/widescreen.cpp).

Loads the quicksave before the village gate at 1280x960 and at 1280x720 (the
same width: 4:3 and 16:9), at the same moments. At 1280x720 everything is 3/4
of the size, so the 4:3 picture scaled by 3/4 must be found in the wide one:
  - a loading screen: in the middle, black on both sides;
  - the menu's signpost and the scene around the hero: in the middle;
  - the hero's panel at the left edge, the minimap at the right one;
  - with the mouse in the strip a wide screen adds, the camera stands still
    (its edges scroll, not the 4:3 picture's), and the minimap's button at its
    new place hides the minimap;
  - the frame dragged to select units is drawn where the mouse drags it, and
    the ground clicked is the ground under the mouse.

Works in a temp data dir, never the user's. Uses the frozen set of
check_village.py, <data dir>/checks/village (outside git); skipped (exit 0)
when it is missing. EI_WIDE_KEEP=<dir> keeps the screenshots. ~60 s.
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import BUILD, ROOT  # noqa: E402
from check_shadows import FROZEN  # noqa: E402

W, H = 1280, 720
DRAG = ((250, 330), (330, 400))  # the frame dragged, in the UI's 800x600
WALK = (675, 378)                # the ground clicked
FIT = H * 4 // 3               # the 4:3 picture's width in the wide one
OFF = (W - FIT) // 2


def route(w, h):
    """The input; positions in the UI's 800x600, from the middle, or from the
    left (L) or the right (R) edge."""
    u = h / 600
    at = {"M": (w - 800 * u) / 2, "L": 0, "R": w - 800 * u}

    def go(t, x, y, side="M"):
        return f"{t} pointer {(at[side] + x * u) / 2:.1f} {y * u / 2:.1f}"
    return ["5.0 shot menu",
            go(6.0, 432, 225), "6.3 click left 0.5",     # WCZYTAJ GRE
            go(9.0, 160, 168), "9.3 click left 0.4",     # SZYBKI ZAPIS
            go(10.0, 200, 550), "10.3 click left 0.5",   # OK
            go(16.0, 400, 330), "17.0 shot scene",
            go(17.2, 760, 300, "R"), "17.7 shot still1", "19.2 shot still2",
            go(19.4, 792, 14, "R"), "19.7 click left 0.2", "21.0 shot nomap",
            go(21.2, *DRAG[0]), "21.5 click left 1.5", go(21.8, *DRAG[1]), "22.5 shot drag",
            go(23.5, *WALK), "24.0 click left 0.2", "24.6 shot walk"]


def run(td, w, h):
    out = os.path.join(td, f"{w}x{h}")
    d = os.path.join(out, "evilislands")
    os.makedirs(os.path.join(d, "install", "saves"))
    shutil.copytree(os.path.join(FROZEN, "saveq"), os.path.join(d, "install", "saves", "saveq"))
    shutil.copytree(os.path.join(FROZEN, "config"), os.path.join(d, "install", "config"))
    shutil.copy(os.path.join(FROZEN, "registry.txt"), d)
    shots = os.path.join(out, "shots")
    os.mkdir(shots)
    inp = os.path.join(out, "input.txt")
    with open(inp, "w") as f:
        f.write("\n".join(route(w, h)) + "\n")
    env = dict(os.environ, XDG_DATA_HOME=out, EVILISLANDS_BACKGROUND="1",
               EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_VSYNC="1",
               EVILISLANDS_RESOLUTION=f"{w}x{h}", EVILISLANDS_HD_TEXTURES="off",
               EVILISLANDS_SHOT_DIR=shots, EVILISLANDS_SHOT_EVERY="1000000",
               EVILISLANDS_TEST_INPUT=inp)
    proc = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                            cwd=BUILD, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        t0 = time.time()
        while time.time() - t0 < 35 and not os.path.exists(os.path.join(shots, "walk.bmp")):
            if proc.poll() is not None:
                raise SystemExit(f"FAIL ({w}x{h}): the game exited with {proc.returncode}")
            time.sleep(0.2)
        time.sleep(0.5)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()

    def load(path):
        if not path or not os.path.exists(path):
            raise SystemExit(f"FAIL ({w}x{h}): a screenshot is missing: {path}")
        return Image.open(path).convert("RGB")
    # Presents outside the scene (front_*): the loading screens' frames, many in
    # a row, and now and then a single one of the menu or the game.
    bursts, last = [[]], 0
    for path in sorted(glob.glob(os.path.join(shots, "front_*.bmp"))):
        t = os.path.getmtime(path)
        if t - last > 0.5:
            bursts.append([])
        bursts[-1].append(path)
        last = t
    burst = max(bursts, key=len)
    if len(burst) < 10:
        raise SystemExit(f"FAIL ({w}x{h}): no loading screen, only {len(burst)} frames in a row")
    img = {"loading": load(burst[len(burst) // 2])}
    for name in ("menu", "scene", "still1", "still2", "nomap", "drag", "walk"):
        img[name] = load(os.path.join(shots, name + ".bmp"))
    return img


def gray(img):
    return np.asarray(img.convert("L"), float)


def like(a, b):
    """The correlation of two pictures of one size."""
    return float(np.corrcoef(a.ravel(), b.ravel())[0, 1])


def main():
    if not os.path.isdir(FROZEN):
        print(f"SKIP: no frozen save at {FROZEN}")
        return
    td = tempfile.mkdtemp(prefix="ei_wide_")
    fails = []

    def expect(ok, what):
        print(("ok:   " if ok else "FAIL: ") + what)
        if not ok:
            fails.append(what)
    try:
        full, wide = run(td, 1280, 960), run(td, W, H)

        def same(name, what, box, side, least):
            """`box` of the UI's 800x600 in both pictures. (Stretched as the game
            did it, the boxes below come to 0.03 to 0.57.)"""
            x0, y0, x1, y1 = (v * H // 600 for v in box)
            small = gray(full[name].resize((FIT, H), Image.LANCZOS))[y0:y1, x0:x1]
            at = {"M": OFF, "L": 0, "R": W - FIT}[side]
            r = like(small, gray(wide[name])[y0:y1, at + x0:at + x1])
            expect(r > least, f"{what} has its 4:3 shape and place ({r:.3f})")

        sides = np.asarray(wide["loading"])
        sides = max(sides[:, :OFF].max(), sides[:, W - OFF:].max())
        expect(sides == 0, f"the loading screen has black sides (brightest {sides})")
        # Which of its pictures it shows is random, so no comparison: a 4:3 one
        # reaches both edges of the middle.
        lit = [np.asarray(wide["loading"])[:, x:x + 40].max() for x in (OFF, W - OFF - 40)]
        expect(min(lit) > 24, f"the loading screen fills the middle ({min(lit)})")
        same("menu", "the menu", (350, 120, 480, 450), "M", 0.9)
        same("scene", "the scene", (250, 150, 550, 420), "M", 0.8)
        same("scene", "the hero's panel", (0, 100, 40, 222), "L", 0.9)
        same("scene", "the minimap", (625, 20, 800, 160), "R", 0.8)
        # The scene right of the hero, who moves even when standing; without
        # the panels. A camera moved by 2 pixels already comes below 0.9.
        a, b = (gray(wide[n])[250:430, 700:1030] for n in ("still1", "still2"))
        expect(like(a, b) > 0.98, f"the camera stands still off the edges ({like(a, b):.3f})")
        a, b = (gray(wide[n])[20:190, W - 210:] for n in ("still2", "nomap"))
        expect(like(a, b) < 0.6, f"the minimap's button hides it ({like(a, b):.3f})")

        def at(x, y):
            return round(OFF + x * H / 600), round(y * H / 600)
        # The frame's upright sides are light lines, a pixel wide.
        (x0, y0), (x1, y1) = (at(*p) for p in DRAG)
        pic = gray(wide["drag"])[y0 + 3:y1 - 3]
        lines = [float(np.median(pic[:, x - 2:x + 3].max(axis=1))) for x in (x0, x1)]
        expect(min(lines) > 150, f"the dragged frame is at the mouse ({lines})")
        # The bright green ring of where the hero walks to is around the click.
        x, y = at(*WALK)
        r, g, b = np.moveaxis(np.asarray(wide["walk"], int)[y - 60:y + 60, x - 150:x + 150], 2, 0)
        ys, xs = np.nonzero((g > 140) & (g > r + 50) & (g > b + 50))
        ring = xs >= 0
        if len(xs):  # the dots of the way to it are left of it
            ring = xs > xs.max() - 60
        off = abs(float(xs[ring].max() + xs[ring].min()) / 2 - 150) if len(xs) else None
        expect(off is not None and off < 30, f"the ground clicked is under the mouse (off by {off} px)")
    finally:
        keep = os.environ.get("EI_WIDE_KEEP")
        if keep:
            shutil.copytree(td, keep, dirs_exist_ok=True)
        shutil.rmtree(td, ignore_errors=True)
    if fails:
        raise SystemExit(f"FAIL: {len(fails)} of the comparisons")
    print("OK: a wide screen shows more, and stretches nothing")


if __name__ == "__main__":
    main()
