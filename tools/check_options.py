#!/usr/bin/env python3
"""Regression check: the game's EnableSelfShadowing path (src/terrain_shadow.cpp).

With the option on, the landscape's lighting asks 0x6C92C0 whether the ground
shadows each vertex; the native version of that ray walk must give the
lifted one's result bit for bit (EVILISLANDS_TL_CHECK=1 runs both and counts
differences). Loads the quicksave before the village gate with the option on
and fails unless the check saw at least 1024 calls and no mismatch; with it
off (the default) the ray must not be asked at all.

Works in a temp data dir, never the user's. Uses the frozen set of
check_village.py, <data dir>/checks/village (outside git); skipped (exit 0)
when it is missing. ~40 s.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import BUILD, ROOT  # noqa: E402

DATA = os.path.expanduser("~/Library/Application Support/evilislands")
FROZEN = os.path.join(DATA, "checks", "village")
ROUTE = [
    "6.0 pointer 341 150", "6.3 click left 0.5",    # WCZYTAJ GRE
    "9.0 pointer 160 112", "9.3 click left 0.4",    # SZYBKI ZAPIS
    "10.0 pointer 187 367", "10.3 click left 0.5",  # OK
]
NAME = "terrain self-shadow ray"


def run(td, name, selfshadow, seconds):
    d = os.path.join(td, name, "evilislands")
    os.makedirs(os.path.join(d, "install", "saves"))
    shutil.copytree(os.path.join(FROZEN, "saveq"), os.path.join(d, "install", "saves", "saveq"))
    shutil.copytree(os.path.join(FROZEN, "config"), os.path.join(d, "install", "config"))
    with open(os.path.join(FROZEN, "registry.txt")) as f:
        reg = f.read()
    reg, n = re.subn(r"(?m)^(enableselfshadowing\t\d\t)\w+$", rf"\g<1>{selfshadow:02x}000000", reg)
    if not n:
        raise SystemExit("FAIL: no enableselfshadowing in the frozen registry.txt")
    with open(os.path.join(d, "registry.txt"), "w") as f:
        f.write(reg)
    inp = os.path.join(td, name, "input.txt")
    with open(inp, "w") as f:
        f.write("\n".join(ROUTE) + "\n")
    log = os.path.join(td, name, "log.txt")
    env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, name), EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off",
               EVILISLANDS_VSYNC="1", EVILISLANDS_RESOLUTION="1280x800",
               EVILISLANDS_HD_TEXTURES="off", EVILISLANDS_TEST_INPUT=inp,
               EVILISLANDS_TL_CHECK="1")
    with open(log, "w") as lf:
        proc = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                                cwd=BUILD, env=env, stdout=lf, stderr=subprocess.STDOUT)
        try:
            t0 = time.time()
            while time.time() - t0 < seconds and proc.poll() is None:
                time.sleep(0.2)
            if proc.poll() is not None:
                raise SystemExit(f"FAIL ({name}): the game exited with {proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
    calls = mismatches = 0
    for line in open(log, errors="replace"):
        m = re.search(NAME + r": (\d+) calls, (\d+) mismatches", line)
        if m:
            calls, mismatches = int(m[1]), int(m[2])
    return calls, mismatches


def main():
    if not os.path.isdir(os.path.join(FROZEN, "saveq")):
        print(f"SKIP: no frozen save at {FROZEN}")
        return
    td = tempfile.mkdtemp(prefix="ei_options_")
    try:
        calls, bad = run(td, "on", 1, 40)
        print(f"self-shadowing on: {calls}+ ray walks checked, {bad} differ from the lifted code")
        if calls < 1024:
            raise SystemExit("FAIL: the landscape asked for hardly any self-shadow rays")
        if bad:
            raise SystemExit("FAIL: the native ray walk differs from the lifted one")
        calls, _ = run(td, "off", 0, 30)
        print(f"self-shadowing off: {calls}+ ray walks")
        if calls:
            raise SystemExit("FAIL: self-shadow rays with the option off")
        print("OK: the native self-shadow ray equals the lifted one")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
