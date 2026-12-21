#!/usr/bin/env python3
"""Regression check: the main menu plays its MP3 music.

The game's music player finds Miles' MP3 codec with RIB_find_file_provider,
puts it on a sample with AIL_set_sample_processor and calls the codec's
ASI_stream_* functions through the Miles 5.0 HSAMPLE itself; the MP3 is
read with winmm mmio*. Before that worked the menu was silent.

Runs the game to the main menu with <ID>_AUDIO_DUMP (raw stereo f32le of
the device output, 44.1 kHz) and compares its waveform with FFmpeg's decode
of stream/main.mp3 at the best lag.

The music starts a variable time after launch (start-up speed, machine
load) and at a sub-window phase, so the check waits until the dump holds
enough audio after the music onset instead of cutting at a fixed time,
and compares the waveform. (With 50 ms envelope windows at a fixed 3..8 s the
correlation ranged 0.59-0.95 between runs: the music is sample-exact
every run, but the menu mixes sporadic ambient sounds over it at random
times, and the envelope phase against the file was arbitrary.)
"""
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))
RATE = 44100
WIN = RATE // 200          # 5 ms
SEG_S = 5                  # seconds of music compared
ONSET_LEVEL = 0.005
TIMEOUT = 60               # s from launch until enough audio was dumped


def envelope(raw):
    n = len(raw) // 8
    out = []
    for w in range(n // WIN):
        vals = struct.unpack_from(f"<{WIN * 2}f", raw, w * WIN * 8)
        out.append(math.sqrt(sum(v * v for v in vals) / len(vals)))
    return out


def onset(env):
    """First 5 ms window index of 100 ms of sustained sound, or None."""
    run = 0
    for i, v in enumerate(env):
        run = run + 1 if v > ONSET_LEVEL else 0
        if run >= 20:
            return i - 19
    return None


def mono(raw):
    a = np.frombuffer(raw[: len(raw) // 8 * 8], dtype="<f4").reshape(-1, 2)
    return a.mean(axis=1).astype(np.float64)


def xcorr(seg, ref):
    """Best normalized cross-correlation of seg inside ref (sample level;
    the dump is the decoder's output, so identical audio gives ~1.0 at
    any phase)."""
    n = 1 << (len(ref) + len(seg)).bit_length()
    x = np.fft.irfft(np.fft.rfft(ref, n) * np.conj(np.fft.rfft(seg, n)), n)
    x = x[: len(ref) - len(seg) + 1]
    c = np.concatenate(([0.0], np.cumsum(ref * ref)))
    e = c[len(seg):] - c[: len(ref) - len(seg) + 1]
    norm = np.sqrt(e * np.dot(seg, seg))
    r = np.where(norm > 0, x / np.where(norm > 0, norm, 1), 0)
    k = int(np.argmax(r))
    return float(r[k]), k


def corr(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = math.sqrt(sum((x - ma) ** 2 for x in a))
    db = math.sqrt(sum((y - mb) ** 2 for y in b))
    return num / (da * db) if da and db else 0.0


def have_enough(path):
    """Dump holds the onset plus 1 s + SEG_S s of sound."""
    try:
        raw = open(path, "rb").read()
    except OSError:
        return False
    on = onset(envelope(raw[: len(raw) // 8 * 8]))
    return on is not None and len(raw) // 8 >= (on * WIN + (SEG_S + 2) * RATE)


def main():
    td = tempfile.mkdtemp(prefix="ei_music_")
    p = None
    try:
        dump = os.path.join(td, "out.raw")
        env = dict(os.environ, XDG_DATA_HOME=os.path.join(td, "data"),
                   EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off", EVILISLANDS_AUDIO_DUMP=dump)
        p = subprocess.Popen([os.path.join(BUILD, "evilislands"),
                              os.path.join(ROOT, "original")],
                             cwd=BUILD, env=env, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        t0 = time.time()
        while time.time() - t0 < TIMEOUT and p.poll() is None:
            time.sleep(1.0)
            if have_enough(dump):
                break
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        raw = open(dump, "rb").read() if os.path.exists(dump) else b""
        game = envelope(raw)
        if len(game) < 200:
            raise SystemExit("FAIL: no audio captured")
        on = onset(game)
        if on is None:
            raise SystemExit("FAIL: the menu is silent (no music)")
        start = on + 200  # 1 s after the onset
        seg = game[start:start + SEG_S * 200]
        if len(seg) < SEG_S * 200:
            raise SystemExit("FAIL: not enough audio after the music began "
                             f"({len(game) / 200:.1f} s dumped, onset {on / 200:.2f} s)")
        ref_raw = subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-i",
             os.path.join(ROOT, "original", "stream", "main.mp3"), "-t", "20",
             "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"],
            capture_output=True, check=True).stdout
        level = math.sqrt(sum(v * v for v in seg) / len(seg))
        gseg = mono(raw[start * WIN * 8:(start + SEG_S * 200) * WIN * 8])
        rmono = mono(ref_raw)
        _, lag = xcorr(gseg, rmono)
        # The menu also plays sporadic ambient sounds over the music (at
        # random times, the same few samples in every run), which spoil the
        # correlation of whole windows by a run-dependent amount. The music
        # is what matches in most half-second blocks: use their median.
        blk = RATE // 2
        cs = [float(np.corrcoef(gseg[i:i + blk], rmono[lag + i:lag + i + blk])[0, 1])
              for i in range(0, len(gseg) - blk + 1, blk)]
        best = sorted(cs)[len(cs) // 2]
        print(f"music onset {on / 200:.2f} s, level {level:.4f}, median "
              f"half-second waveform correlation with main.mp3 {best:.3f} "
              f"(blocks {' '.join(f'{c:.2f}' for c in cs)}) at {lag / RATE:.2f} s")
        if level < 0.005:
            raise SystemExit("FAIL: the menu is silent (no music)")
        if best < 0.6:  # unrelated audio: about 0; this music: 0.85-0.97
            raise SystemExit("FAIL: menu audio does not follow stream/main.mp3")
        print("OK: main menu plays stream/main.mp3")
    finally:
        if p is not None and p.poll() is None:
            p.kill()
            p.wait()
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
