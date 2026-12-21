#!/usr/bin/env python3
"""Regression check: the full-screen movies (src/movies.cpp).

- The two logos play at startup, each to its last frame, and are on the
  screen also when it is wide (the first is 4:3, taller than a wide screen
  when as wide as it).
- STARTUP_LOGOS=off leaves them out.
- Esc skips one movie at a time, and the new game's intro plays with the
  logos off.

Works in temp data dirs, never the user's. The runs go side by side: ~30 s.
"""
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import BUILD, ROOT, load  # noqa: E402

LOGOS = ["fishtank", "nival"]
NEW_GAME = ["2.0 pointer 205 97", "2.2 click left 0.6",    # NOWA GRA
            "3.5 pointer 150 215", "3.7 click left 0.6"]   # difficulty OK


def run(td, name, seconds, route=(), shots=False, **settings):
    """The movies played: [(name, last frame, frames)]; a movie frame's path."""
    d = os.path.join(td, name)
    os.makedirs(os.path.join(d, "shots"))
    with open(os.path.join(d, "input.txt"), "w") as f:
        f.write("\n".join(route) + "\n")
    env = dict(os.environ, XDG_DATA_HOME=d, EVILISLANDS_BACKGROUND="1",
               EVILISLANDS_TEST_INPUT=os.path.join(d, "input.txt"),
               EVILISLANDS_SHOT_DIR=os.path.join(d, "shots"),
               **{"EVILISLANDS_" + k: v for k, v in settings.items()})
    if shots:  # the movie's frames (front_*), not the menu's
        env["EVILISLANDS_SHOT_EVERY"] = "1000000"
    log = os.path.join(d, "log.txt")
    with open(log, "w") as lf:
        proc = subprocess.Popen([os.path.join(BUILD, "evilislands"), os.path.join(ROOT, "original")],
                                cwd=BUILD, env=env, stdout=lf, stderr=subprocess.STDOUT)
        time.sleep(seconds)
        died = proc.poll()
        proc.kill()
        proc.wait()
    if died is not None:
        raise SystemExit(f"FAIL ({name}): the game exited with {died}")
    movies = []
    for line in open(log, errors="replace"):
        if m := re.search(r"BinkOpen\(.*\\(\w+)\.bik", line, re.I):
            movies.append([m[1].lower(), None, None])
        elif m := re.search(r"BinkClose at frame (\d+)/(\d+)", line):
            movies[-1][1:] = int(m[1]), int(m[2])
    frames = sorted(os.listdir(os.path.join(d, "shots")))
    return ([tuple(m) for m in movies if not m[0].startswith("progres")],
            os.path.join(d, "shots", frames[len(frames) // 2]) if frames else None)


def lit(path):
    """The share of a frame's bytes that are not black."""
    b, off = load(path)[:2]
    px = b[off::97]
    return sum(v > 24 for v in px) / len(px)


def main():
    with tempfile.TemporaryDirectory() as td, ThreadPoolExecutor() as pool:
        whole = pool.submit(run, td, "whole", 27)
        wide = pool.submit(run, td, "wide", 8, shots=True, RESOLUTION="1280x800")
        off = pool.submit(run, td, "off", 12, NEW_GAME + ["6.0 key Escape 0.1"],
                          STARTUP_LOGOS="off", RESOLUTION="800x600")
        skip = pool.submit(run, td, "skip", 8, ["2.0 key Escape 0.1", "4.0 key Escape 0.1"])

        movies = whole.result()[0]
        if [m[0] for m in movies] != LOGOS or any(m[1] != m[2] for m in movies):
            raise SystemExit(f"FAIL: the logos did not play to their end: {movies}")
        frame = wide.result()[1]
        if not frame or lit(frame) < 0.1:
            raise SystemExit("FAIL: the first logo is not shown on a wide screen")
        movies = skip.result()[0]
        if [m[0] for m in movies] != LOGOS or any(m[1] in (None, m[2]) for m in movies):
            raise SystemExit(f"FAIL: Esc did not skip the logos one by one: {movies}")
        movies = off.result()[0]
        if [m[0] for m in movies] != ["intro"] or movies[0][1] in (None, movies[0][2]):
            raise SystemExit(f"FAIL: expected only the intro, skipped by Esc: {movies}")
    print("OK: logos play, show on a wide screen, can be turned off; Esc skips movies")


if __name__ == "__main__":
    main()
