#!/usr/bin/env python3
"""Regression check: the credits (AUTORZY) scroll their text over the picture.

The game has a RichEdit control draw an RTF file on a white surface, which it
blits with white as the source colour key. Opens the credits at 16 and at 32
bits and fails unless there is grey text in the middle, it has moved up a few
seconds later, nothing is left of the white, and Escape leads out again.

Works in a temp data dir. EI_CREDITS_KEEP=<dir> keeps the screenshots. ~50 s.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import BUILD, ROOT, load  # noqa: E402

ROUTE = [
    "6.0 pointer 327 250", "6.3 click left 0.4",  # AUTORZY
    "17.0 shot first", "20.0 shot second",
    "20.5 key Escape 0.2",
]
END = 24
PANEL = (16, 200, 1264, 600)  # the text's surface
COLUMN = (540, 200, 740, 600)  # where the centred lines are
REGISTRY = """[hkcu]
[hkcu\\software]
[hkcu\\software\\nival interactive]
[hkcu\\software\\nival interactive\\evilislands]
[hkcu\\software\\nival interactive\\evilislands\\general settings]
videocolordepthinbits\t4\t%02x000000
"""


def count(img, box, pred):
    """Matching pixels of each row of the box."""
    b, off, w, h, bpp, stride, down = img
    rows = []
    for y in range(box[1], box[3]):
        row = off + (y if down else h - 1 - y) * stride
        rows.append(sum(pred(b[i:i + 3]) for i in range(row + box[0] * bpp, row + box[2] * bpp, bpp)))
    return rows


def run(td, bits):
    d = os.path.join(td, str(bits))
    shots = os.path.join(d, "shots")
    os.makedirs(shots)
    os.makedirs(os.path.join(d, "evilislands"))
    with open(os.path.join(d, "evilislands", "registry.txt"), "w") as f:
        f.write(REGISTRY % bits)
    inp = os.path.join(d, "input.txt")
    with open(inp, "w") as f:
        f.write("\n".join(ROUTE) + "\n")
    env = dict(os.environ, XDG_DATA_HOME=d, EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off",
               EVILISLANDS_VSYNC="1", EVILISLANDS_RESOLUTION="1280x800", EVILISLANDS_HD_TEXTURES="off",
               EVILISLANDS_SHOT_DIR=shots, EVILISLANDS_TEST_INPUT=inp)
    log = os.path.join(d, "log.txt")
    with open(log, "w") as lf:
        proc = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                                cwd=BUILD, env=env, stdout=lf, stderr=subprocess.STDOUT)
        try:
            t0 = time.time()
            while time.time() - t0 < END and proc.poll() is None:
                time.sleep(0.2)
            if proc.poll() is not None:
                raise SystemExit(f"FAIL ({bits} bits): the game exited with {proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
    text = []
    for name in ("first", "second"):
        path = os.path.join(shots, name + ".bmp")
        if not os.path.exists(path):
            raise SystemExit(f"FAIL ({bits} bits): no screenshot '{name}'")
        img = load(path)
        white = sum(count(img, PANEL, lambda p: min(p) > 240))
        rows = count(img, COLUMN, lambda p: min(p) > 180 and max(p) - min(p) < 12)
        print(f"{bits} bits, {name}: {sum(rows)} text pixels, {white} white ones")
        if white > 100:
            raise SystemExit(f"FAIL ({bits} bits): the white behind the text shows")
        if sum(rows) < 500:
            raise SystemExit(f"FAIL ({bits} bits): no text")
        text.append(rows)

    # The second picture's rows match the first's moved up by some distance.
    def differ(up):
        return sum(abs(a - b) for a, b in zip(text[0][up:], text[1])) / (len(text[0]) - up)
    up = min(range(1, 300), key=differ)
    print(f"{bits} bits: scrolled up by {up} px, {differ(up):.2f} px a row differ (unmoved: {differ(0):.2f})")
    if differ(up) > differ(0) * 0.3:
        raise SystemExit(f"FAIL ({bits} bits): the text does not scroll")
    with open(log, errors="replace") as f:
        # The picture is a one-frame movie, open while the credits are.
        if "BinkClose" not in f.read().partition("Titles.bik")[2]:
            raise SystemExit(f"FAIL ({bits} bits): Escape does not leave the credits")


def main():
    td = tempfile.mkdtemp(prefix="ei_credits_")
    try:
        for bits in (16, 32):
            run(td, bits)
        print("OK: the credits scroll over the picture, and Escape leaves them")
    finally:
        keep = os.environ.get("EI_CREDITS_KEEP")
        if keep:
            shutil.copytree(td, keep, dirs_exist_ok=True)
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
