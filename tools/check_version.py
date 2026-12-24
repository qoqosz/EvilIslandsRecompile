#!/usr/bin/env python3
"""Regression check: the main menu shows "Recomp: <version>" under the game's
own "Wersja 1.06".

Runs the game twice with a temporary data dir: once with the game's own text
only (EVILISLANDS_ORIGINAL_VERSION=1), once normally. At the bottom right of
the menu the first line must be the same in both, and the second line must be
there only in the normal run; `--version` and the startup line must print the
version in CMakeLists.txt, and the patched res/texts.res in the overlay must
hold the text. EI_VERSION_SHOT=<path.png> keeps the screenshot.
"""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))
BOX = (660, 470, 800, 530)  # both lines of the label, in a 800x600 frame
LINE2 = 502  # the second line starts below this row


def project_version():
    m = re.search(r"project\(EvilIslands VERSION ([0-9.]+)", open(os.path.join(ROOT, "CMakeLists.txt")).read())
    return m.group(1)


def load_bmp(path):
    b = open(path, "rb").read()
    off = struct.unpack_from("<I", b, 10)[0]
    w, h = struct.unpack_from("<ii", b, 18)
    bpp = struct.unpack_from("<H", b, 28)[0]
    stride = ((w * bpp + 31) // 32) * 4
    H = abs(h)
    px = {}
    return b, off, w, H, bpp, stride, h < 0


def label_pixels(path):
    b, off, w, H, bpp, stride, topdown = load_bmp(path)
    l, t, r, bo = BOX
    out = set()
    for y in range(t, min(bo, H)):
        row = off + (y if topdown else H - 1 - y) * stride
        for x in range(l, min(r, w)):
            i = row + x * (bpp // 8)
            if min(b[i], b[i + 1], b[i + 2]) > 170:  # the label is near white
                out.add((x, y))
    return out


def run(td, extra_env, secs=8):
    # The game rarely dies at startup with a host SIGSEGV: retry once.
    try:
        return run_once(td, extra_env, secs)
    except SystemExit:
        return run_once(td, extra_env, secs)


def run_once(td, extra_env, secs=8):
    shots = os.path.join(td, "shots")
    shutil.rmtree(shots, ignore_errors=True)
    os.mkdir(shots)
    env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
               EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_VSYNC="1",
               EVILISLANDS_SHOT_EVERY="30", EVILISLANDS_SHOT_FROM="1",
               EVILISLANDS_SHOT_DIR=shots, **extra_env)
    p = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                         cwd=BUILD, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, errors="replace")
    try:
        out, _ = p.communicate(timeout=secs)
    except subprocess.TimeoutExpired:
        p.kill()
        out, _ = p.communicate()
    files = sorted(f for f in os.listdir(shots) if f.startswith("frame_"))
    if not files:
        raise SystemExit("FAIL: no screenshots captured")
    return out, os.path.join(shots, files[-1])


def main():
    ver = project_version()
    r = subprocess.run([os.path.join(BUILD, "evilislands"), "--version"], capture_output=True, text=True)
    if r.stdout.strip() != "evilislands " + ver:
        raise SystemExit("FAIL: --version printed %r, expected %s" % (r.stdout, ver))
    td = tempfile.mkdtemp(prefix="ei_version_")
    try:
        _, base = run(td, {"EVILISLANDS_ORIGINAL_VERSION": "1"})
        a = label_pixels(base)  # the next run reuses the shots dir
        log, patched = run(td, {})
        if "starting Evil Islands %s from" % ver not in log:
            raise SystemExit("FAIL: startup line lacks the version")
        tex = open(os.path.join(td, "data", "evilislands", "install", "res", "texts.res"), "rb").read()
        if b"Wersja 1.06\r\nRecomp: %s\r\n" % ver.encode() not in tex:
            raise SystemExit("FAIL: overlay texts.res not patched")
        b = label_pixels(patched)
        a1, b1 = ({p for p in s if p[1] < LINE2} for s in (a, b))
        a2, b2 = a - a1, b - b1
        if len(a1) < 100 or a1 != b1:
            raise SystemExit("FAIL: the game's own version line is missing or changed "
                             "(%d, %d pixels, %d differ)" % (len(a1), len(b1), len(a1 ^ b1)))
        if a2 or len(b2) < 100:
            raise SystemExit("FAIL: second line: %d pixels without the patch, %d with it"
                             % (len(a2), len(b2)))
        keep = os.environ.get("EI_VERSION_SHOT")
        if keep:
            subprocess.run(["sips", "-s", "format", "png", patched, "--out", keep],
                           capture_output=True)
        print("OK: menu shows the original version line and Recomp: %s below it" % ver)
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
