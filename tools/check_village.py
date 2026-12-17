#!/usr/bin/env python3
"""Regression check: entering the village from the quicksave does not crash.

Works on a COPY of the user data dir (XDG_DATA_HOME points at a temp dir;
the real one is only read). Loads install/saves/saveq through the main
menu, walks to the village gate (minimap click, ground click), closes the
zone-change tutorial page, confirms "Opusc strefe Gry" and waits for the
village scene: the game must still run, write no crash report, and the
last frame must show the village dialogue box (cream text on dark brown)
over a lit scene. Skipped (exit 0) when there is no saveq to copy.

Pointer positions are window points = guest pixels / 2 at 1280x800.
Runs ~100 s, so it is not in run_checks.sh's default list unless the
game checks are enabled (it is, last).
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import BUILD, ROOT, load  # noqa: E402

DATA = os.path.expanduser("~/Library/Application Support/evilislands")
ROUTE = [
    "7.0 pointer 345 150", "7.3 click left 0.5",      # WCZYTAJ GRE
    "18.0 pointer 128 112", "18.3 click left 0.4",    # slot SZYBKI ZAPIS
    "19.0 pointer 160 367", "19.3 click left 0.5",    # OK
    "40.0 pointer 566 51", "40.3 click left 0.3",     # minimap: village
    "49.0 pointer 320 235", "49.3 click left 0.3",    # ground at the gate
    "76.0 pointer 318 316", "76.3 click left 0.5",    # close tutorial page
    "77.5 pointer 320 372", "77.7 click left 0.1",    # re-centre on the hero
    "78.0 click left 0.1",
    "84.0 shot gate",
    "87.0 pointer 239 253", "87.3 click left 0.3",    # confirm zone change
    "125.0 shot village",
]
END = 130


def cream_text(path, box):
    b, off, w, H, B, stride, td = load(path)
    l, t, r, bo = box
    n = 0
    for y in range(t, bo, 2):
        row = off + (y if td else H - 1 - y) * stride
        for x in range(l, r, 2):
            i = row + x * B
            if b[i + 2] > 200 and b[i + 1] > 190 and b[i] > 140:
                n += 1
    return n


def main():
    if not os.path.isdir(os.path.join(DATA, "install", "saves", "saveq")):
        print("SKIP: no install/saves/saveq in the user data dir")
        return
    td = tempfile.mkdtemp(prefix="ei_village_")
    proc = None
    try:
        shutil.copytree(DATA, os.path.join(td, "data", "evilislands"))
        crashes = os.path.join(td, "data", "evilislands", "crashes")
        shutil.rmtree(crashes, ignore_errors=True)
        shots = os.path.join(td, "shots")
        os.mkdir(shots)
        inp = os.path.join(td, "input.txt")
        with open(inp, "w") as f:
            f.write("\n".join(ROUTE) + "\n")
        env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
                   EVILISLANDS_BACKGROUND="1", EVILISLANDS_VSYNC="1",
                   EVILISLANDS_RESOLUTION="1280x800",
                   EVILISLANDS_SHOT_DIR=shots, EVILISLANDS_TEST_INPUT=inp)
        if os.environ.get("EI_VILLAGE_FOREGROUND"):   # real window, not background
            env.pop("EVILISLANDS_BACKGROUND")
        if os.environ.get("EI_VILLAGE_FULLSCREEN"):
            env["EVILISLANDS_FULLSCREEN"] = "desktop"
        proc = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                                cwd=BUILD, env=env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        t0 = time.time()
        while time.time() - t0 < END and proc.poll() is None:
            time.sleep(0.5)
        alive = proc.poll() is None
        reports = glob.glob(os.path.join(crashes, "*"))
        for r in reports:
            print(open(r, errors="replace").read()[:1500])
        if reports or not alive:
            raise SystemExit(f"FAIL: game {'crashed' if reports else 'exited'} "
                             f"(crash reports: {len(reports)}, exit code {proc.poll()})")
        gate = os.path.join(shots, "gate.bmp")
        village = os.path.join(shots, "village.bmp")
        if not (os.path.exists(gate) and os.path.exists(village)):
            raise SystemExit("FAIL: missing screenshots (route did not reach the gate)")
        # Zone-change dialogue: text in the middle box at 1280x800.
        if cream_text(gate, (320, 340, 960, 420)) < 150:
            raise SystemExit("FAIL: zone-change confirmation not shown (route went wrong)")
        n = cream_text(village, (260, 560, 1000, 770))
        print(f"village dialogue text px: {n}")
        if n < 300:
            raise SystemExit("FAIL: village scene / dialogue box not rendered")
        print("OK: village loads from the quicksave, no crash report")
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
