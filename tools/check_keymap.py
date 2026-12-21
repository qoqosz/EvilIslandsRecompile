#!/usr/bin/env python3
"""Regression check: a key binding can be remapped in Options > Controls.

Opens Options > Sterowanie (controls), selects the "run" row with a click,
double-clicks it (the game then waits for a key), presses a free key (G),
confirms with the check mark, leaves from the main menu and requires that
install/config/keyboard.ini (in a scratch data directory, never the real
one) changed from "Z run" to "G run". The click before the double click
makes a host click counter report 1, 2, 3 where Windows reports a single
and a double click.

The scratch data directory starts with the game's defaults (800x600).
"""
import os
import re
import shutil
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))

# Window points (the 800x600 game is shown at 2 pixels per point).
OPTIONS = (209, 163)
TUTORIAL_OK = (200, 245)  # first-run help page of the options screen
CONTROLS = (88, 145)
RUN_ROW = (150, 133)
OK = (125, 275)
EXIT = (205, 211)


def main():
    td = tempfile.mkdtemp(prefix="ei_keymap_")
    try:
        script = os.path.join(td, "input.txt")
        lines = [
            "2.5 pointer %d %d" % OPTIONS, "2.7 click left 0.2",
            "4.0 pointer %d %d" % TUTORIAL_OK, "4.2 click left 0.2",
            "5.0 pointer %d %d" % CONTROLS, "5.2 click left 0.2",
            "6.5 pointer %d %d" % RUN_ROW, "6.7 click left 0.1",
            "7.4 doubleclick left",
            "8.5 key G 0.1",
            "9.5 pointer %d %d" % OK, "9.7 click left 0.2",
            "11.5 pointer %d %d" % EXIT, "11.7 click left 0.2",
            "13.0 shot done",
        ]
        with open(script, "w") as f:
            f.write("\n".join(lines) + "\n")
        data = os.path.join(td, "data")
        shots = os.path.join(td, "shots")
        os.mkdir(shots)
        env = dict(os.environ, XDG_DATA_HOME=data, EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off",
                   EVILISLANDS_SHOT_DIR=shots, EVILISLANDS_TEST_INPUT=script)
        try:
            r = subprocess.run([os.path.join(BUILD, "evilislands"),
                                os.path.join(ROOT, "original")], cwd=BUILD, env=env,
                               capture_output=True, text=True, errors="replace",
                               timeout=40, check=False)
        except subprocess.TimeoutExpired:
            raise SystemExit("FAIL: the game did not exit within 40 s")
        log = r.stdout + r.stderr
        if "ExitProcess(0)" not in log:
            raise SystemExit("FAIL: no clean exit\n" + "\n".join(log.splitlines()[-8:]))
        ini = None
        for dp, _, fs in os.walk(data):
            if "keyboard.ini" in fs:
                ini = os.path.join(dp, "keyboard.ini")
        if not ini:
            raise SystemExit("FAIL: keyboard.ini was not written")
        text = open(ini).read()
        if not re.search(r"^G run\s*$", text, re.M) or re.search(r"^Z run\s*$", text, re.M):
            raise SystemExit("FAIL: run is not rebound to G: " +
                             " ".join(l for l in text.splitlines() if l.endswith("run")))
        print("OK: run rebound from Z to G and saved in keyboard.ini")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
