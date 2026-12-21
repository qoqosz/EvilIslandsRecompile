#!/usr/bin/env python3
"""Regression check: entering the village from the quicksave does not crash.

Works on a COPY of the user data dir (XDG_DATA_HOME points at a temp dir;
the real one is only read). Loads install/saves/saveq through the main
menu, walks to the village gate (minimap click, ground click), closes the
zone-change tutorial page, confirms "Opusc strefe Gry" and waits for the
village scene: the game must still run, write no crash report, and the
last frame must show the village dialogue box (cream text on dark brown)
over a lit scene.

The save and the settings the route depends on are frozen in
<data dir>/checks/village/ (outside git, never touched by playing):
saveq (quicksave just before the village gate), registry.txt and config/
(key bindings, camera options, tutorial pages already seen). They replace
the live ones in the temp copy, so playing does not change the route.
Skipped (exit 0) when saveq is missing; freeze a new set by copying
install/saves/saveq, registry.txt and install/config there.

Pointer positions are window points = guest pixels / 2 at 1280x800.
Runs ~130 s on a fixed timeline that depends on game state (camera
options, which tutorial pages were seen), so it is a MANUAL check, not in
run_checks.sh: the wvsprintfA stack bug it was written for is pinned by
ctest hle_abi_win32 and tools/check_hle_abi.py. EI_VILLAGE_KEEP=<dir>
keeps the screenshots. As of 2026-12-18 the frozen set (save from
2026-12-17 20:46, registry and config from then) reaches the zone-change
confirmation but lands on the global-map tutorial page, not the village
dialogue: the route needs re-recording.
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
FROZEN = os.path.join(DATA, "checks", "village", "saveq")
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
    if not os.path.isdir(FROZEN):
        print(f"SKIP: no frozen village save at {FROZEN}")
        return
    td = tempfile.mkdtemp(prefix="ei_village_")
    proc = None
    try:
        # Not the merged HD textures (800 MB).
        shutil.copytree(DATA, os.path.join(td, "data", "evilislands"), symlinks=True,
                        ignore=shutil.ignore_patterns("hd"))
        saveq = os.path.join(td, "data", "evilislands", "install", "saves", "saveq")
        shutil.rmtree(saveq, ignore_errors=True)
        shutil.copytree(FROZEN, saveq)
        frozen_dir = os.path.dirname(FROZEN)
        tmp_data = os.path.join(td, "data", "evilislands")
        if os.path.isfile(os.path.join(frozen_dir, "registry.txt")):
            shutil.copy2(os.path.join(frozen_dir, "registry.txt"),
                         os.path.join(tmp_data, "registry.txt"))
        if os.path.isdir(os.path.join(frozen_dir, "config")):
            cfg = os.path.join(tmp_data, "install", "config")
            shutil.rmtree(cfg, ignore_errors=True)
            shutil.copytree(os.path.join(frozen_dir, "config"), cfg)
        crashes = os.path.join(td, "data", "evilislands", "crashes")
        shutil.rmtree(crashes, ignore_errors=True)
        shots = os.path.join(td, "shots")
        os.mkdir(shots)
        inp = os.path.join(td, "input.txt")
        with open(inp, "w") as f:
            f.write("\n".join(ROUTE) + "\n")
        env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
                   EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_VSYNC="1",
                   EVILISLANDS_RESOLUTION="1280x800", EVILISLANDS_HD_TEXTURES="off",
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
        if os.environ.get("EI_VILLAGE_KEEP"):   # keep the screenshots to look at
            shutil.copytree(shots, os.environ["EI_VILLAGE_KEEP"], dirs_exist_ok=True)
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
