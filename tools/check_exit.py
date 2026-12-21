#!/usr/bin/env python3
"""Regression check: leaving from the main menu exits cleanly.

On exit the game releases one reference to its IDirect3DDevice7 and then
deletes the state blocks it recorded at startup. The device used to drop
all state blocks on any Release, so DeleteStateBlock failed and the game
showed "Can't delete state block 1. (0x0010F49C) Unrecognized error
value." before quitting with exit code -1.

Runs to the main menu, clicks "Wyjście" (exit) and requires ExitProcess(0)
with no message box, within the time limit. Also checks the presenter
holds a frame cap (<ID>_MAX_FPS) on the menu.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))


def main():
    td = tempfile.mkdtemp(prefix="ei_exit_")
    try:
        script = os.path.join(td, "input.txt")
        with open(script, "w") as f:
            # Exit sign on the main menu signpost (window points, 400x300).
            f.write("10.0 pointer 205 211\n10.3 click left 0.2\n")
        env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
                   EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_TEST_INPUT=script,
                   EVILISLANDS_MAX_FPS="25", EVILISLANDS_FPS_REPORT="3")
        try:
            r = subprocess.run([os.path.join(BUILD, "evilislands"),
                                os.path.join(ROOT, "original")],
                               cwd=BUILD, env=env,
                               capture_output=True, text=True, errors="replace",
                               timeout=30, check=False)
            log = r.stdout + r.stderr
        except subprocess.TimeoutExpired as e:
            raise SystemExit("FAIL: the game did not exit within 30 s")
        boxes = [l for l in log.splitlines() if l.startswith("MessageBox:")]
        if boxes:
            raise SystemExit("FAIL: message box on exit: " + boxes[0])
        if "ExitProcess(0)" not in log:
            m = re.search(r"ExitProcess\((\d+)\)", log)
            raise SystemExit("FAIL: no clean exit (%s)" %
                             (m.group(0) if m else "no ExitProcess"))
        fps = [float(x) for x in re.findall(r"fps: ([\d.]+)", log)]
        if not fps or not all(24.0 <= f <= 25.5 for f in fps):
            raise SystemExit(f"FAIL: frame cap 25 not held (fps reports {fps})")
        print(f"OK: exit from the menu is clean (ExitProcess(0)); frame cap held "
              f"({', '.join(f'{f:.1f}' for f in fps)} fps at MAX_FPS=25)")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
