#!/usr/bin/env python3
"""Regression check: spell hotkeys cast, and F5 writes a quick save.

Runs the menu -> difficulty -> tutorial flow, then in the ruins:
  - key 1 picks the first quick spell (healing), a click on the hero casts
    it: the mana bar under the portrait drops;
  - Alt+1 casts the same spell on the hero at once: the bar drops again
    (needs Alt to reach the game as a key of its own: the game keeps
    its own Alt flag from WM_SYSKEYDOWN VK_MENU);
  - F5 quick-saves into saves/saveq under the user data dir.

The mana bar is 2 px per point, at y=207 from x=40 (50 mana: 100 px).
Frames are matched to run time by their file modification time.
"""
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import load, run_game  # noqa: E402
from check_hero_move import frame_at  # noqa: E402

CAST_AT = 24.0
ALT_AT = 31.0
SAVE_AT = 36.0


def mana_px(path):
    b, off, w, H, B, stride, td = load(path)
    y = 207
    row = off + (y if td else H - 1 - y) * stride
    n = 0
    for x in range(30, 150):
        i = row + x * B
        bb, g, r = b[i], b[i + 1], b[i + 2]
        if bb > 150 and r < 120 and bb - r > 60:
            n += 1
    return n


def lowest(frames, t0, a, b):
    vals = [mana_px(p) for p in frames if a <= os.path.getmtime(p) - t0 <= b]
    return min(vals) if vals else None


def main():
    td = tempfile.mkdtemp(prefix="ei_spell_")
    try:
        t0 = time.time()
        frames = run_game(td, [
            "2.0 pointer 205 97", "2.2 click left 0.6",     # NOWA GRA
            "3.5 pointer 150 215", "3.7 click left 0.6",    # difficulty OK
            "4.8 key Escape 0.1",     # skip the intro movie
            "9.5 pointer 199 238", "9.7 click left 0.8",    # close tutorial page
            f"{CAST_AT:.1f} pointer 250 210", f"{CAST_AT + 0.3:.1f} key 1 0.15",
            f"{CAST_AT + 1.0:.1f} pointer 199 160", f"{CAST_AT + 1.3:.1f} click left 0.3",
            f"{ALT_AT:.1f} key Left_Alt 0.6", f"{ALT_AT + 0.2:.1f} key 1 0.15",
            f"{SAVE_AT:.1f} key F5 0.2",
        ], timeout=SAVE_AT + 5)
        if not frames or os.path.getmtime(frames[-1]) - t0 < SAVE_AT + 2:
            raise SystemExit("FAIL: run too short or no screenshots")
        before = frame_at(frames, t0, CAST_AT - 0.2)
        start = mana_px(before)
        after_click = lowest(frames, t0, CAST_AT + 2, ALT_AT - 0.2)
        pre_alt = mana_px(frame_at(frames, t0, ALT_AT - 0.2))
        after_alt = lowest(frames, t0, ALT_AT + 1, SAVE_AT - 0.5)
        print(f"mana bar px: start {start}, after 1+click {after_click}, "
              f"before Alt+1 {pre_alt}, after Alt+1 {after_alt}")
        if start < 80:
            raise SystemExit("FAIL: mana bar not found at full mana")
        if after_click is None or start - after_click < 16:
            raise SystemExit("FAIL: key 1 + click on the hero did not cast")
        if after_alt is None or pre_alt - after_alt < 4:
            raise SystemExit("FAIL: Alt+1 did not cast on the hero")
        info = os.path.join(td, "data", "evilislands", "install", "saves", "saveq", "info.sav")
        if not os.path.exists(info) or os.path.getmtime(info) < t0 + SAVE_AT - 1:
            raise SystemExit(f"FAIL: F5 wrote no quick save ({info})")
        print("OK: spell hotkey + click casts, Alt+hotkey self-casts, F5 quick-saves")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
