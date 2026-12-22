#!/usr/bin/env python3
"""Regression check: the kept shadows (src/shadow_cache.cpp) look like the
game's own.

Loads the quicksave before the village gate three times, with every shadow
on, at the same moment each: as shipped, with EVILISLANDS_SHADOW_CACHE=0
(the game redraws the shadows itself) and without shadows. The pixels that
the shadows change must be the same in the first two.

Works in a temp data dir, never the user's. Uses the frozen set of
check_village.py, <data dir>/checks/village (outside git); skipped (exit 0)
when it is missing. EI_SHADOWS_KEEP=<dir> keeps the screenshots. ~60 s.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import BUILD, ROOT, load  # noqa: E402

DATA = os.path.expanduser("~/Library/Application Support/evilislands")
FROZEN = os.path.join(DATA, "checks", "village")
# Pointer positions are guest pixels / 2 at 1280x800.
ROUTE = [
    "6.0 pointer 341 150", "6.3 click left 0.5",    # WCZYTAJ GRE
    "9.0 pointer 160 112", "9.3 click left 0.4",    # SZYBKI ZAPIS
    "10.0 pointer 187 367", "10.3 click left 0.5",  # OK
    "17.0 shot scene",
]
END = 19
ON = dict(shadowquality=2, unitshadow=1, buildingshadow=1, florashadow=1)
# The scene without the panels, the hero (he moves) and the sparks.
SCENE = (300, 140, 1280, 780)
HERO = (590, 390, 690, 480)
PORTRAIT = (590, 640, 700, 800)
SPARKS = (300, 610, 460, 780)


def run(td, name, values, env_extra):
    d = os.path.join(td, name, "evilislands")
    os.makedirs(os.path.join(d, "install", "saves"))
    shutil.copytree(os.path.join(FROZEN, "saveq"), os.path.join(d, "install", "saves", "saveq"))
    shutil.copytree(os.path.join(FROZEN, "config"), os.path.join(d, "install", "config"))
    with open(os.path.join(FROZEN, "registry.txt")) as f:
        reg = f.read()
    for key, v in values.items():
        reg, n = re.subn(rf"(?m)^({key}\t\d\t)\w+$", rf"\g<1>{v:02x}000000", reg)
        if not n:
            raise SystemExit(f"FAIL: no {key} in the frozen registry.txt")
    with open(os.path.join(d, "registry.txt"), "w") as f:
        f.write(reg)
    shots = os.path.join(td, name, "shots")
    os.mkdir(shots)
    inp = os.path.join(td, name, "input.txt")
    with open(inp, "w") as f:
        f.write("\n".join(ROUTE) + "\n")
    env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, name), EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off",
               EVILISLANDS_VSYNC="1", EVILISLANDS_RESOLUTION="1280x800",
               EVILISLANDS_HD_TEXTURES="off", EVILISLANDS_SHOT_DIR=shots,
               EVILISLANDS_TEST_INPUT=inp, **env_extra)
    proc = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                            cwd=BUILD, env=env, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        t0 = time.time()
        while time.time() - t0 < END and proc.poll() is None:
            time.sleep(0.2)
        if proc.poll() is not None:
            raise SystemExit(f"FAIL ({name}): the game exited with {proc.returncode}")
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
    shot = os.path.join(shots, "scene.bmp")
    if not os.path.exists(shot):
        raise SystemExit(f"FAIL ({name}): no screenshot")
    return load(shot)


def inside(x, y, box):
    return box[0] <= x < box[2] and box[1] <= y < box[3]


def pixels(img):
    b, off, w, h, bpp, stride, td = img
    out = []
    for y in range(SCENE[1], SCENE[3]):
        row = off + (y if td else h - 1 - y) * stride
        for x in range(SCENE[0], SCENE[2]):
            if not any(inside(x, y, box) for box in (HERO, PORTRAIT, SPARKS)):
                out.append(sum(b[row + x * bpp:row + x * bpp + 3]))
    return out


def main():
    if not os.path.isdir(os.path.join(FROZEN, "saveq")):
        print(f"SKIP: no frozen save at {FROZEN}")
        return
    td = tempfile.mkdtemp(prefix="ei_shadows_")
    try:
        kept = pixels(run(td, "kept", ON, {"EVILISLANDS_SHADOW_CACHE": "1"}))
        own = pixels(run(td, "own", ON, {"EVILISLANDS_SHADOW_CACHE": "0"}))
        none = pixels(run(td, "none", dict(ON, shadowquality=0), {}))
        # Summed over the three channels.
        shadow = [i for i, (a, b) in enumerate(zip(own, none)) if abs(a - b) > 24]
        wrong = sum(abs(kept[i] - own[i]) > 24 for i in shadow)
        extra = sum(abs(a - b) > 24 for a, b in zip(kept, own)) - wrong
        print(f"shadows change {len(shadow)} pixels; kept ones differ in {wrong} of them "
              f"and in {extra} others")
        if len(shadow) < 10000:
            raise SystemExit("FAIL: hardly any shadows in the scene")
        if wrong > len(shadow) * 0.02 or extra > len(kept) * 0.02:
            raise SystemExit("FAIL: the kept shadows look different")
        print("OK: the kept shadows look like the game's own")
    finally:
        keep = os.environ.get("EI_SHADOWS_KEEP")
        if keep:
            shutil.copytree(td, keep, dirs_exist_ok=True)
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
