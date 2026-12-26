#!/usr/bin/env python3
"""Regression check: a model in the hero's panel is whole on a wide screen.

The panel is moved to the screen's edge there (src/widescreen.cpp), and the
model in it with the camera's matrices. The parts that cross the screen's edge
are drawn with a matrix of their own: the head of the orc female, whose hair
is above the screen, stayed behind, beside its body. Loads a save with one in
sight at 1280x800, points at her and looks for the green skin of her face
above the shoulders.

Works in a temp data dir, never the user's. Uses a frozen save31, config/ and
registry.txt in <data dir>/checks/portrait (outside git); skipped (exit 0)
when missing. EI_PORTRAIT_KEEP=<file.png> keeps the screenshot. ~25 s.
"""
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

FROZEN = os.path.expanduser("~/Library/Application Support/evilislands/checks/portrait")
ROUTE = ["6.0 pointer 341 150", "6.3 click left 0.5",   # WCZYTAJ GRE
         "9.0 pointer 187 367", "9.3 click left 0.5",   # OK (the only save)
         "18.0 pointer 277 147", "20.0 shot orc"]       # the orc female
FACE = (slice(24, 50), slice(85, 145))                  # rows, columns


def main():
    if not os.path.isdir(FROZEN):
        print(f"SKIP: no frozen save at {FROZEN}")
        return
    td = tempfile.mkdtemp(prefix="ei_portrait_")
    try:
        d = os.path.join(td, "evilislands")
        shutil.copytree(os.path.join(FROZEN, "save31"), os.path.join(d, "install", "saves", "save31"))
        shutil.copytree(os.path.join(FROZEN, "config"), os.path.join(d, "install", "config"))
        shutil.copy(os.path.join(FROZEN, "registry.txt"), d)
        inp = os.path.join(td, "input.txt")
        with open(inp, "w") as f:
            f.write("\n".join(ROUTE) + "\n")
        env = dict(os.environ, XDG_DATA_HOME=td, EVILISLANDS_BACKGROUND="1",
                   EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_RESOLUTION="1280x800",
                   EVILISLANDS_HD_TEXTURES="off", EVILISLANDS_SHOT_DIR=td,
                   EVILISLANDS_TEST_INPUT=inp)
        shot = os.path.join(td, "orc.bmp")
        proc = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                                cwd=BUILD, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            t0 = time.time()
            while time.time() - t0 < 35 and not os.path.exists(shot):
                if proc.poll() is not None:
                    raise SystemExit(f"FAIL: the game exited with {proc.returncode}")
                time.sleep(0.2)
            time.sleep(0.5)
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
        if not os.path.exists(shot):
            raise SystemExit("FAIL: no screenshot")
        img = Image.open(shot).convert("RGB")
        if os.environ.get("EI_PORTRAIT_KEEP"):
            img.save(os.environ["EI_PORTRAIT_KEEP"])
        r, g, b = np.moveaxis(np.asarray(img, int)[FACE], 2, 0)
        skin = int(((g > 90) & (g > b + 15) & (r > 70)).sum())
        if skin < 120:
            raise SystemExit(f"FAIL: no head on the orc's shoulders ({skin} pixels of skin)")
        print(f"OK: the orc in the panel has her head on ({skin} pixels of skin)")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
