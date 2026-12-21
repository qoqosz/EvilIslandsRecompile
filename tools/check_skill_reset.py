#!/usr/bin/env python3
"""Regression check: "Resetuj umiejętności" on the camp's skills screen
(src/skill_reset.cpp).

Loads a save made on the global map, opens the skills screen and compares
its lists (skills, known and available abilities, with their prices):
  - a press on the button changes them;
  - X puts them back exactly;
  - a press and V keeps them, and a further press does nothing.

Works in a temp data dir, never the user's. Frozen in <data dir>/checks/camp
(outside git): save1, any save made on the global map whose first hero has
trained something, and config/tutorial.ini with the global map's and the
camp's tutorial pages already seen (from install/config of a played
profile). Skipped (exit 0) when they are missing.
EI_SKILLS_KEEP=<dir> keeps the screenshots. Runs ~30 s.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import BUILD, ROOT, load  # noqa: E402

DATA = os.path.expanduser("~/Library/Application Support/evilislands")
FROZEN = os.path.join(DATA, "checks", "camp")
# Pointer positions are guest pixels / 2 at 800x600. Every shot is taken
# with the pointer away from the lists.
AWAY, BUTTON, V, X = "pointer 300 290", "pointer 150 129", "pointer 16 235", "pointer 84 235"
ROUTE = [
    "7.0 pointer 213 122", "7.3 click left 0.4",    # WCZYTAJ GRE
    "9.5 pointer 84 59", "9.8 click left 0.3",      # the only save
    "10.5 pointer 100 275", "10.8 click left 0.4",  # V
    "17.0 pointer 30 277", "17.3 click left 0.4",   # the global map's chest
    "19.5 pointer 320 237", "19.8 click left 0.4",  # Umiejetnosci/Czary
]
t = 21.0
for press, shot in ((None, "before"), (BUTTON, "reset"), (X, "cancel"), (BUTTON, "again"),
                    (V, "accept"), (BUTTON, "twice")):
    if press:
        ROUTE += [f"{t:.1f} {press}", f"{t + 0.2:.1f} click left 0.2"]
    ROUTE += [f"{t + 0.7:.1f} {AWAY}", f"{t + 1.3:.1f} shot {shot}"]
    t += 1.6
END = t + 5


def lists(shots, name):
    """The skill and ability lists' pixels, without the button's row."""
    b, off, w, h, bpp, stride, td = load(os.path.join(shots, name + ".bmp"))
    rows = []
    for y in [*range(135, 242), *range(305, 490)]:
        row = off + (y if td else h - 1 - y) * stride
        rows.append(bytes(b[row + 210 * bpp:row + 592 * bpp]))
    return rows


def main():
    if not os.path.isdir(FROZEN):
        print(f"SKIP: no frozen camp save at {FROZEN}")
        return
    td = tempfile.mkdtemp(prefix="ei_skills_")
    proc = None
    try:
        saves = os.path.join(td, "data", "evilislands", "install", "saves")
        os.makedirs(saves)
        shutil.copytree(os.path.join(FROZEN, "save1"), os.path.join(saves, "save1"))
        shutil.copytree(os.path.join(FROZEN, "config"), os.path.join(saves, "..", "config"))
        shots = os.path.join(td, "shots")
        os.mkdir(shots)
        inp = os.path.join(td, "input.txt")
        with open(inp, "w") as f:
            f.write("\n".join(ROUTE) + "\n")
        env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
                   EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_VSYNC="1",
                   EVILISLANDS_RESOLUTION="800x600", EVILISLANDS_HD_TEXTURES="off",
                   EVILISLANDS_SHOT_DIR=shots, EVILISLANDS_TEST_INPUT=inp)
        proc = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                                cwd=BUILD, env=env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        t0, last = time.time(), os.path.join(shots, "twice.bmp")
        while time.time() - t0 < END and proc.poll() is None and not os.path.exists(last):
            time.sleep(0.2)
        time.sleep(0.5)
        if proc.poll() is not None:
            raise SystemExit(f"FAIL: the game exited ({proc.returncode})")
        if os.environ.get("EI_SKILLS_KEEP"):
            shutil.copytree(shots, os.environ["EI_SKILLS_KEEP"], dirs_exist_ok=True)
        if not os.path.exists(last):
            raise SystemExit(f"FAIL: missing screenshots, only {sorted(os.listdir(shots))}")
        s = {n: lists(shots, n) for n in ("before", "reset", "cancel", "again", "accept", "twice")}
        changed = sum(a != b for a, b in zip(s["before"], s["reset"]))
        print(f"rows changed by the reset: {changed} of {len(s['before'])}")
        if changed < 60:
            raise SystemExit("FAIL: the button did not reset the skills")
        if s["cancel"] != s["before"]:
            raise SystemExit("FAIL: X did not undo the reset")
        if not s["again"] == s["reset"] == s["accept"]:
            raise SystemExit("FAIL: V did not keep the reset")
        if s["twice"] != s["accept"]:
            raise SystemExit("FAIL: a second reset changed something")
        print("OK: the reset shows, X undoes it, V keeps it")
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
