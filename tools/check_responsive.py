#!/usr/bin/env python3
"""Regression check: a loading screen keeps the window system served.

macOS shows the spinning wait cursor when an app does not service its
window events for about 2 s; the guest runs on the main thread, and a
level load used to go 1 s or more without pumping them. SwARc now serves
them from a periodic hook in the import calls. EVILISLANDS_PUMP_LOG=1
reports every stretch of more than 250 ms; the tutorial island load
(New game, difficulty dialog, load) must have none of 500 ms or more.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_cursor import BUILD, ROOT  # noqa: E402

LIMIT_MS = 500


def main():
    td = tempfile.mkdtemp(prefix="ei_responsive_")
    try:
        os.makedirs(os.path.join(td, "data"))
        env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
                   EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_PUMP_LOG="1",
                   EVILISLANDS_TEST_INPUT=os.path.join(ROOT, "tests", "input", "tutorial_move.txt"))
        log = os.path.join(td, "log.txt")
        with open(log, "w") as f:
            try:
                subprocess.run([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                               cwd=BUILD, env=env, stdout=f, stderr=f, timeout=22, check=False)
            except subprocess.TimeoutExpired:
                pass
        text = open(log, errors="replace").read()
        if "gfx: presenting" not in text or "progres1.bik" not in text.lower():
            raise SystemExit("FAIL: the run did not reach the tutorial load\n" + text[-800:])
        gaps = [(float(m.group(1)), float(m.group(2)))
                for m in re.finditer(r"pump: (\d+) ms since .* \(t=([\d.]+) s\)", text)]
        worst = max(gaps, default=(0.0, 0.0))
        print(f"stretches over 250 ms: {len(gaps)}, worst {worst[0]:.0f} ms (t={worst[1]:.1f} s)")
        if worst[0] >= LIMIT_MS:
            raise SystemExit(f"FAIL: window events unserved for {worst[0]:.0f} ms (limit {LIMIT_MS})")
        print("OK: loading keeps the window system served")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
