#!/usr/bin/env python3
"""Unit test of the game cursor's pixel rule (src/ei_cursor_pixels.h)."""
import os
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = r'''
#include <cstdio>
#include "ei_cursor_pixels.h"
int main() {
  int bad = 0;
  auto chk = [&](bool ok, const char* what) { if (!ok) { std::printf("FAIL: %s\n", what); bad++; } };
  // mask all ones + black colour: the background shows
  chk(ei::CursorPixel(0xFF000000u, 0xFFFF) == 0, "transparent");
  // mask zero: the colour, black included, is opaque
  chk(ei::CursorPixel(0xFF000000u, 0x0000) == 0xFF000000u, "opaque black");
  chk(ei::CursorPixel(0xFFE0C040u, 0x0000) == 0xFFE0C040u, "opaque colour");
  // mask ones but a colour: the colour is OR-ed on, so it shows
  chk(ei::CursorPixel(0xFF102030u, 0xFFFF) == 0xFF102030u, "colour over full mask");
  // partial mask with black colour: part of the background is kept; shown opaque
  chk(ei::CursorPixel(0xFF000000u, 0x7BEF) == 0xFF000000u, "partial mask");
  // alpha of the input does not matter
  chk(ei::CursorPixel(0x00000000u, 0xFFFF) == 0, "input alpha ignored");
  if (!bad) std::puts("ok");
  return bad;
}
'''


def main():
    with tempfile.TemporaryDirectory() as td:
        cpp = os.path.join(td, "t.cpp")
        exe = os.path.join(td, "t")
        open(cpp, "w").write(SRC)
        subprocess.run(["c++", "-std=c++20", "-I", os.path.join(ROOT, "src"), cpp, "-o", exe],
                       check=True)
        r = subprocess.run([exe], capture_output=True, text=True)
        print(r.stdout.strip())
        raise SystemExit(r.returncode)


if __name__ == "__main__":
    main()
