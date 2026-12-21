#!/usr/bin/env python3
"""Regression check: in-game camera input and the Options volume slider.

In the ruins after the intro:
  - wheel up zooms the camera in (3D view changes);
  - wheel down zooms back out;
  - right-button drag with relative motion rotates the camera;
  - edge panning moves the camera away and double-clicking the bottom hero
    portrait recentres it.
In the Options panel (menu -> OPCJE -> Dźwięk), dragging the music
volume slider knob moves the knob.

Uses TEST_INPUT `shot` markers instead of frame timestamps so it does not
depend on the frame rate.
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import BUILD, ROOT, load  # noqa: E402
from check_hero_move import VIEW, diff, pixels  # noqa: E402


def run_shots(td, lines, timeout):
    shots = os.path.join(td, "shots")
    os.mkdir(shots)
    inp = os.path.join(td, "input.txt")
    with open(inp, "w") as f:
        f.write("\n".join(lines) + "\n")
    env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
               EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_VSYNC="1",
               EVILISLANDS_SHOT_DIR=shots, EVILISLANDS_TEST_INPUT=inp)
    try:
        subprocess.run([os.path.join(BUILD, "evilislands"),
                        os.path.join(ROOT, "original")],
                       cwd=BUILD, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        pass
    return shots


def shot(shots, name):
    p = os.path.join(shots, name + ".bmp")
    if not os.path.exists(p):
        raise SystemExit(f"FAIL: missing shot {name}.bmp")
    return p


def region_diff(a, b, box):
    pa, pb = pixels(a, box), pixels(b, box)
    changed = sum(1 for x, y in zip(pa, pb) if sum(abs(i - j) for i, j in zip(x, y)) > 60)
    return changed / len(pa)


def main():
    td = tempfile.mkdtemp(prefix="ei_cam_")
    try:
        shots = run_shots(td, [
            "2.0 pointer 205 97", "2.2 click left 0.6",     # NOWA GRA
            "3.5 pointer 150 215", "3.7 click left 0.6",    # difficulty OK
            "4.8 key Escape 0.1",     # skip the intro movie
            "9.5 pointer 199 238", "9.7 click left 0.8",    # close tutorial page
            "26.0 shot cam_before",
            "26.2 pointer 1 150",
            "29.0 shot cam_pan",
            "29.4 pointer 200 272",
            "29.6 doubleclick left",
            "31.2 shot cam_recenter",
            "31.6 pointer 250 150",
            "31.7 wheel up", "31.8 wheel up", "31.9 wheel up",
            "33.6 shot cam_zoom_in",
            "34.0 wheel down", "34.1 wheel down", "34.2 wheel down",
            "35.9 shot cam_zoom_out",
            "36.5 pointer 250 150",
            "36.6 click right 1.8",
            "36.8 move 60 0", "36.9 move 60 0", "37.0 move 60 0",
            "39.1 shot cam_drag",
        ], timeout=42)
        a = shot(shots, "cam_before")
        pan = shot(shots, "cam_pan")
        recentre = shot(shots, "cam_recenter")
        b = shot(shots, "cam_zoom_in")
        c = shot(shots, "cam_zoom_out")
        d = shot(shots, "cam_drag")
        panned = diff(a, pan)
        back = diff(pan, recentre)
        home = diff(a, recentre)
        zoom_in = diff(recentre, b)
        zoom_out = diff(b, c)
        rotate = diff(c, d)
        print(f"view change: edge pan {panned:.3f}, recentre {back:.3f} "
              f"(home diff {home:.3f}), wheel in {zoom_in:.3f}, "
              f"back out {zoom_out:.3f}, right-drag {rotate:.3f}")
        if panned < 0.15:
            raise SystemExit("FAIL: edge pan did not move the camera")
        if back < 0.15 or home > 0.10:
            raise SystemExit("FAIL: double-click portrait did not recentre")
        if zoom_in < 0.15 or zoom_out < 0.15:
            raise SystemExit("FAIL: wheel did not zoom the camera")
        if rotate < 0.15:
            raise SystemExit("FAIL: right-button drag did not rotate the camera")

        # Options -> Dźwięk: drag the music slider knob left.
        td2 = os.path.join(td, "opt")
        os.mkdir(td2)
        shots = run_shots(td2, [
            "2.0 pointer 200 163", "2.2 click left 0.6",     # OPCJE
            "3.5 pointer 20 20", "5.0 key H 0.2",            # dismiss help
            "6.0 pointer 90 97", "6.2 click left 0.5",       # Dźwięk tab
            "7.0 shot opt_before",
            "7.5 pointer 322 97", "7.7 click left 1.2",      # grab music knob
            "7.95 pointer 280 97", "8.05 pointer 270 97",
            "9.5 shot opt_after",
        ], timeout=11)
        before = shot(shots, "opt_before")
        after = shot(shots, "opt_after")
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
