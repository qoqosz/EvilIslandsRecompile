#!/usr/bin/env python3
"""Regression check: in-game camera input and the Options volume slider.

In the ruins after the intro:
  - wheel up zooms the camera in (3D view changes);
  - wheel down zooms back out;
  - right-button drag with relative motion rotates the camera.
In the Options panel (menu -> OPCJE -> Dźwięk), dragging the music
volume slider knob moves the knob.
"""
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import load, run_game  # noqa: E402
from check_hero_move import VIEW, diff, frame_at, pixels  # noqa: E402

WHEEL_AT = 27.0
DRAG_AT = 33.0


def region_diff(a, b, box):
    """Share of samples in `box` whose colour changed noticeably."""
    pa, pb = pixels(a, box), pixels(b, box)
    changed = sum(1 for x, y in zip(pa, pb) if sum(abs(i - j) for i, j in zip(x, y)) > 60)
    return changed / len(pa)


def main():
    td = tempfile.mkdtemp(prefix="ei_cam_")
    try:
        t0 = time.time()
        frames = run_game(td, [
            "2.0 pointer 205 97", "2.2 click left 0.6",     # NOWA GRA
            "3.5 pointer 150 215", "3.7 click left 0.6",    # difficulty OK
            "9.5 pointer 199 238", "9.7 click left 0.8",    # close tutorial page
            f"{WHEEL_AT:.1f} pointer 250 150",
            f"{WHEEL_AT + 0.1:.1f} wheel up", f"{WHEEL_AT + 0.2:.1f} wheel up",
            f"{WHEEL_AT + 0.3:.1f} wheel up",
            f"{WHEEL_AT + 2.5:.1f} wheel down", f"{WHEEL_AT + 2.6:.1f} wheel down",
            f"{WHEEL_AT + 2.7:.1f} wheel down",
            f"{DRAG_AT:.1f} pointer 250 150",
            f"{DRAG_AT + 0.1:.1f} click right 1.5",
            f"{DRAG_AT + 0.3:.1f} move 60 0", f"{DRAG_AT + 0.4:.1f} move 60 0",
            f"{DRAG_AT + 0.5:.1f} move 60 0",
        ], timeout=40, shot_every=10)
        if not frames:
            raise SystemExit("FAIL: no game screenshots")
        a = frame_at(frames, t0, WHEEL_AT - 0.5)
        b = frame_at(frames, t0, WHEEL_AT + 2.0)
        c = frame_at(frames, t0, DRAG_AT - 0.3)
        d = frames[-1]
        if not a or not b or not c or not d or os.path.getmtime(d) - t0 < DRAG_AT + 1.5:
            raise SystemExit("FAIL: run too short or missing frames")
        zoom_in = diff(a, b)
        zoom_out = diff(b, c)
        rotate = diff(c, d)
        print(f"view change: wheel in {zoom_in:.3f}, back out {zoom_out:.3f}, "
              f"right-drag {rotate:.3f}")
        if zoom_in < 0.15 or zoom_out < 0.15:
            raise SystemExit("FAIL: wheel did not zoom the camera")
        if rotate < 0.15:
            raise SystemExit("FAIL: right-button drag did not rotate the camera")

        # Options -> Dźwięk: drag the music slider knob left.
        td2 = os.path.join(td, "opt")
        os.mkdir(td2)
        t1 = time.time()
        opt = run_game(td2, [
            "2.0 pointer 200 163", "2.2 click left 0.6",     # OPCJE
            "3.5 pointer 20 20", "5.0 key H 0.2",            # dismiss help
            "6.0 pointer 90 97", "6.2 click left 0.5",       # Dźwięk tab
            "7.5 pointer 322 97", "7.7 click left 1.2",      # grab music knob
            "7.95 pointer 280 97", "8.05 pointer 270 97",
        ], timeout=11, shot_every=5)
        if not opt:
            raise SystemExit("FAIL: no options screenshots")
        before = frame_at(opt, t1, 7.2)
        after = opt[-1]
        if not before or os.path.getmtime(after) - t1 < 9.0:
            raise SystemExit("FAIL: options run too short")
        box = (520, 180, 690, 205)  # music volume slider track
        moved = region_diff(before, after, box)
        print(f"music slider region change {moved:.3f}")
        if moved < 0.05:
            raise SystemExit("FAIL: music volume slider did not move")
        print("OK: wheel zoom, right-drag camera rotation and Options volume slider")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
