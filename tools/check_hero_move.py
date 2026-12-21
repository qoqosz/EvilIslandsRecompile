#!/usr/bin/env python3
"""Regression check: the hero walks when the ground is clicked.

Runs the menu -> difficulty -> tutorial flow, waits until the hero has
stood up and the intro voice line ended (his scripted command only
finishes when the line's end-of-sample callback fires), then clicks the
ground twice. The camera follows the hero, so a walk shows up as a large
change of the 3D view; before the clicks the view is still.

Also checks the intro dialogue line's width: the game lays words out with
GetTextExtentPoint32 on a window DC and draws them on a surface DC, so a
font selected into the window DC must be honoured (else words with wide
gaps: the line ended near x=445 instead of x=418).

Frames are matched to run time by their file modification time.
"""
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import load, run_game  # noqa: E402

# 3D view between the HUD panels (portrait/minimap at the top, icons and
# portrait at the bottom).
VIEW = (190, 170, 610, 470)
CLICK_AT = 20.0


def pixels(path, box, step=3):
    b, off, w, H, B, stride, td = load(path)
    l, t, r, bo = box
    out = []
    for y in range(t, bo, step):
        row = off + (y if td else H - 1 - y) * stride
        for x in range(l, r, step):
            i = row + x * B
            out.append((b[i], b[i + 1], b[i + 2]))
    return out


def diff(a, b):
    """Share of view samples whose colour changed noticeably."""
    pa, pb = pixels(a, VIEW), pixels(b, VIEW)
    changed = sum(1 for x, y in zip(pa, pb) if sum(abs(i - j) for i, j in zip(x, y)) > 60)
    return changed / len(pa)


def dialogue_right_edge(path):
    """Rightmost cream text pixel of the text window's second line."""
    b, off, w, H, B, stride, td = load(path)
    best = -1
    for y in range(42, 59):
        row = off + (y if td else H - 1 - y) * stride
        for x in range(185, 615):
            i = row + x * B
            bb, g, r = b[i], b[i + 1], b[i + 2]
            if r > 180 and g > 170 and bb > 120 and r - bb > 20:
                best = max(best, x)
    return best


def frame_at(frames, t0, t):
    """Last frame written before run time t (seconds)."""
    best = None
    for p in frames:
        if os.path.getmtime(p) - t0 <= t:
            best = p
    return best


def main():
    td = tempfile.mkdtemp(prefix="ei_move_")
    try:
        t0 = time.time()
        frames = run_game(td, [
            "2.0 pointer 205 97", "2.2 click left 0.6",     # NOWA GRA
            "3.5 pointer 150 215", "3.7 click left 0.6",    # difficulty OK
            "4.8 key Escape 0.1",     # skip the intro movie
            "9.5 pointer 199 238", "9.7 click left 0.8",    # close tutorial page
            f"{CLICK_AT:.1f} pointer 185 167", f"{CLICK_AT + 0.1:.1f} click left 0.3",
            f"{CLICK_AT + 1.0:.1f} pointer 215 167", f"{CLICK_AT + 1.1:.1f} click left 0.3",
            f"{CLICK_AT + 2.0:.1f} pointer 185 167", f"{CLICK_AT + 2.1:.1f} click left 0.3",
        ], timeout=30)
        if not frames:
            raise SystemExit("FAIL: no screenshots captured")
        a = frame_at(frames, t0, CLICK_AT - 3.0)
        b = frame_at(frames, t0, CLICK_AT - 0.2)
        c = frames[-1]
        if not a or not b or a == b or os.path.getmtime(c) - t0 < CLICK_AT + 5:
            raise SystemExit("FAIL: run too short or too few frames around the clicks")
        edge = dialogue_right_edge(b)
        print(f"intro dialogue line ends at x={edge}")
        if edge < 380 or edge > 430:
            raise SystemExit("FAIL: intro dialogue line missing or mis-spaced (expected x 380..430)")
        still, moved = diff(a, b), diff(b, c)
        print(f"view change before clicks {still:.3f}, after clicks {moved:.3f}")
        if still > 0.10:
            raise SystemExit("FAIL: view was not still before the clicks")
        if moved < 0.15:
            raise SystemExit("FAIL: hero did not move (camera did not follow) after ground clicks")
        print("OK: hero walks on ground click; dialogue text spaced correctly")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
