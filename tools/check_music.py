#!/usr/bin/env python3
"""Regression check: the main menu plays its MP3 music.

The game's music player finds Miles' MP3 codec with RIB_find_file_provider,
puts it on a sample with AIL_set_sample_processor and calls the codec's
ASI_stream_* functions through the Miles 5.0 HSAMPLE itself; the MP3 is
read with winmm mmio*. Before that worked the menu was silent.

Runs the game to the main menu with <ID>_AUDIO_DUMP (raw stereo f32le of
the device output, 44.1 kHz) and compares its loudness envelope (50 ms
windows) with FFmpeg's decode of stream/main.mp3 at the best lag.
"""
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build"))
RATE = 44100
WIN = RATE // 20


def envelope(raw):
    n = len(raw) // 8
    out = []
    for w in range(n // WIN):
        vals = struct.unpack_from(f"<{WIN * 2}f", raw, w * WIN * 8)
        out.append(math.sqrt(sum(v * v for v in vals) / len(vals)))
    return out


def corr(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = math.sqrt(sum((x - ma) ** 2 for x in a))
    db = math.sqrt(sum((y - mb) ** 2 for y in b))
    return num / (da * db) if da and db else 0.0


def main():
    td = tempfile.mkdtemp(prefix="ei_music_")
    try:
        dump = os.path.join(td, "out.raw")
        env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
                   EVILISLANDS_BACKGROUND="1", EVILISLANDS_AUDIO_DUMP=dump)
        try:
            subprocess.run([os.path.join(BUILD, "evilislands"),
                            os.path.join(ROOT, "original")],
                           cwd=BUILD, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=14, check=False)
        except subprocess.TimeoutExpired:
            pass
        game = envelope(open(dump, "rb").read()) if os.path.exists(dump) else []
        if len(game) < 200:
            raise SystemExit("FAIL: no audio captured")
        ref_raw = subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-i",
             os.path.join(ROOT, "original", "stream", "main.mp3"), "-t", "20",
             "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"],
            capture_output=True, check=True).stdout
        ref = envelope(ref_raw)
        seg = game[60:160]  # 3 s .. 8 s of the run
        level = math.sqrt(sum(v * v for v in seg) / len(seg))
        best, lag = max((corr(ref[k:k + len(seg)], seg), k)
                        for k in range(0, len(ref) - len(seg)))
        print(f"menu audio level {level:.4f}, envelope correlation with main.mp3 "
              f"{best:.3f} at {lag / 20:.2f} s")
        if level < 0.005:
            raise SystemExit("FAIL: the menu is silent (no music)")
        if best < 0.8:
            raise SystemExit("FAIL: menu audio does not follow stream/main.mp3")
        print("OK: main menu plays stream/main.mp3")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
