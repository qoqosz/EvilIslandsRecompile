#!/usr/bin/env python3
"""Regression check: the native floating-point replacements (src/fp, src/tl) give
the lifted code's results bit for bit.

Loads the quicksave before the village gate with EVILISLANDS_TL_CHECK=1, which
runs every native replacement and the lifted function it replaces on the same
state and reports any difference in what the call writes, in the registers
and in the x87 status. Requires at least 1024 calls (MIN_CALLS: fewer) of each
of the replaced functions below and no mismatch.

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
    "6.0 pointer 341 150", "6.3 click left 0.5",
    "9.0 pointer 160 112", "9.3 click left 0.4",
    "10.0 pointer 187 367", "10.3 click left 0.5",
]
END = 30
NAMES = ["frustum box 4F16A0", "matrix multiply 4D9880", "matrix stack push 4D9B80",
         "quaternion to matrix 4D9AA0", "slot9 TransformSoaOutcode", "slot18 TransformOutcode",
         "slot38 LerpVertex", "slot40 LightVertices", "object cells 5B6A80"]
# Runs once per object while the map loads: this small one has fewer than 1024.
MIN_CALLS = {"object cells 5B6A80": 512}


def main():
    if not os.path.isdir(FROZEN):
        print("SKIP: no frozen village set (tools/check_village.py makes it)")
        return
    with tempfile.TemporaryDirectory() as td:
        d = os.path.join(td, "evilislands")
        os.makedirs(os.path.join(d, "install", "saves"))
        shutil.copytree(os.path.join(FROZEN, "saveq"), os.path.join(d, "install", "saves", "saveq"))
        shutil.copytree(os.path.join(FROZEN, "config"), os.path.join(d, "install", "config"))
        shutil.copy(os.path.join(FROZEN, "registry.txt"), os.path.join(d, "registry.txt"))
        inp = os.path.join(td, "input.txt")
        open(inp, "w").write("\n".join(ROUTE) + "\n")
        log = os.path.join(td, "log.txt")
        env = dict(os.environ, XDG_DATA_HOME=td, EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_VSYNC="1",
                   EVILISLANDS_RESOLUTION="1280x800", EVILISLANDS_HD_TEXTURES="off",
                   EVILISLANDS_TEST_INPUT=inp, EVILISLANDS_TL_CHECK="1")
        with open(log, "w") as lf:
            proc = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                                    cwd=BUILD, env=env, stdout=lf, stderr=lf)
            try:
                t0 = time.time()
                while time.time() - t0 < END and proc.poll() is None:
                    time.sleep(0.2)
                if proc.poll() is not None:
                    sys.exit(f"FAIL: the game exited with {proc.returncode}")
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
        text = open(log, errors="replace").read()
    bad = re.findall(r"tl check: (.*) call \d+: .*", text)
    calls = {}
    for name, n in re.findall(r"tl check: (.*?): (\d+) calls, \d+ mismatches", text):
        calls[name] = max(calls.get(name, 0), int(n))
    for n in NAMES:
        if calls.get(n, 0) < MIN_CALLS.get(n, 1024):
            sys.exit(f"FAIL: {n}: only {calls.get(n, 0)} calls checked")
    if bad:
        sys.exit("FAIL: mismatches in " + ", ".join(sorted(set(bad))))
    print("PASS: " + ", ".join(f"{n} {calls[n]}" for n in NAMES))


if __name__ == "__main__":
    main()
