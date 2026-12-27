#!/usr/bin/env python3
"""Regression check: taking off a wand that sits among a hero's spells
(src/spell_slot_item.cpp). The original game leaves it there and adds a copy
to the inventory on every press.

Loads a save with GoGo's goblin doll in the third spell slot, goes to Estera,
opens her skills screen and checks that:
  - a press on the doll takes it out: the later spells move up one slot;
  - it can be put on from the inventory on the equipment screen, and taken
    off again, which leaves the inventory as it was.

Works in a temp data dir, never the user's. Frozen in
<data dir>/checks/spell_slot_wand (outside git): save1, a save in Gipat's
village next to Estera, whose hero has five entries in the spell list, the
doll third; and config/ as for check_skill_reset.py. Skipped (exit 0) when
missing. EI_WAND_KEEP=<dir> keeps the screenshots. Runs ~40 s.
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
FROZEN = os.path.join(DATA, "checks", "spell_slot_wand")
# Pointer positions are guest pixels / 2 at 1280x800. Every shot is taken
# with the pointer away from the items (one under the pointer turns).
AWAY = "pointer 480 200"
SLOT3, STOCK, QUICK = "pointer 220 33", "pointer 520 367", "pointer 553 33"
ROUTE = [
    "6.0 pointer 340 162", "6.3 click left 0.4",     # WCZYTAJ GRE
    "8.3 pointer 165 79", "8.6 click left 0.3",      # the only save
    "9.3 pointer 187 366", "9.6 click left 0.4",     # V
    "18.0 pointer 231 190", "18.5 click left 0.2",   # Estera
    "22.5 pointer 250 300", "22.9 click left 0.2",   # Umiejetnosci, czary, bron...
    "25.5 pointer 480 316", "25.9 click left 0.2",   # Umiejetnosci/Czary
    f"26.6 {AWAY}", "27.6 shot before",
]
t = 28.0
for press, shot in ((SLOT3, "off"), ("pointer 480 296", "stock"),  # Wyposazenie
                    (STOCK, "on"), (QUICK, "off2")):
    ROUTE += [f"{t:.1f} {press}", f"{t + 0.4:.1f} click left 0.2",
              f"{t + 1.0:.1f} {AWAY}", f"{t + 2.0:.1f} shot {shot}"]
    t += 2.3
END = t + 8
SPELL = [(173 + 133 * i, 67) for i in range(6)]
STOCK_AT, QUICK_AT, QUICK_EMPTY_AT = (1038, 735), (1107, 67), (974, 67)


def cell(shots, name, at):
    """The pixels of the item cell centred at `at`."""
    b, off, w, h, bpp, stride, td = load(os.path.join(shots, name + ".bmp"))
    x, y0 = at
    out = bytearray()
    for y in range(y0 - 30, y0 + 30):
        row = off + (y if td else h - 1 - y) * stride
        out += b[row + (x - 30) * bpp:row + (x + 30) * bpp]
    return bytes(out)


def diff(a, b):
    """Share of the bytes that differ visibly, 0..1. The same icon in another
    slot is scaled a little differently (up to 0.03); two icons give > 0.4."""
    return sum(abs(x - y) > 24 for x, y in zip(a, b)) / len(a)


def main():
    if not os.path.isdir(FROZEN):
        print(f"SKIP: no frozen save at {FROZEN}")
        return
    td = tempfile.mkdtemp(prefix="ei_wand_")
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
                   EVILISLANDS_RESOLUTION="1280x800", EVILISLANDS_HD_TEXTURES="off",
                   EVILISLANDS_SHOT_DIR=shots, EVILISLANDS_TEST_INPUT=inp)
        proc = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                                cwd=BUILD, env=env, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        t0, last = time.time(), os.path.join(shots, "off2.bmp")
        while time.time() - t0 < END and proc.poll() is None and not os.path.exists(last):
            time.sleep(0.2)
        time.sleep(0.5)
        if proc.poll() is not None:
            raise SystemExit(f"FAIL: the game exited ({proc.returncode})")
        if os.environ.get("EI_WAND_KEEP"):
            shutil.copytree(shots, os.environ["EI_WAND_KEEP"], dirs_exist_ok=True)
        if not os.path.exists(last):
            raise SystemExit(f"FAIL: missing screenshots, only {sorted(os.listdir(shots))}")
        before = [cell(shots, "before", p) for p in SPELL]
        off = [cell(shots, "off", p) for p in SPELL]
        if diff(before[2], before[3]) < 0.1 or diff(before[4], before[5]) < 0.1:
            raise SystemExit("FAIL: the skills screen with the doll did not open")
        want = before[:2] + before[3:6]
        moved = [round(diff(a, b), 3) for a, b in zip(off, want)]
        print(f"spell slots after taking the doll off, difference from expected: {moved}")
        if max(moved) > 0.1:
            raise SystemExit("FAIL: the doll did not leave the spells")
        if diff(cell(shots, "off", STOCK_AT), cell(shots, "before", STOCK_AT)) < 0.1:
            raise SystemExit("FAIL: the doll did not reach the inventory")
        empty = cell(shots, "stock", QUICK_EMPTY_AT)
        if diff(cell(shots, "on", QUICK_AT), empty) < 0.1:
            raise SystemExit("FAIL: the doll could not be put on")
        if diff(cell(shots, "off2", QUICK_AT), empty) > 0.02:
            raise SystemExit("FAIL: the doll could not be taken off again")
        if diff(cell(shots, "off2", STOCK_AT), cell(shots, "stock", STOCK_AT)) > 0.02:
            raise SystemExit("FAIL: the inventory changed after putting the doll on and off")
        print("OK: the doll leaves the spells once, and goes on and off as a quick item")
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
