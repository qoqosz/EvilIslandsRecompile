#!/bin/bash
# Re-lift game.exe and its two DLLs into generated/ (never edit it by hand).
#   tools/relift.sh
# 3dfpfpu.dll is lifted at 0x11000000 (declared in src/main.cpp lifted_dlls).
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
LIFT=SwARc/out/build/debug/tools/lifter_x86/recomp_lift
cmake --build SwARc/out/build/debug --target recomp_lift -j 8 >/dev/null
rm -rf generated/*
"$LIFT" \
  --exe original/game.exe --symbols analysis/symbols/game --manifest lifter.manifest \
  --module original/2dintmmx.dll --symbols analysis/symbols/2dintmmx --manifest lifter.manifest \
  --module original/3dfpfpu.dll --symbols analysis/symbols/3dfpfpu --manifest tl.manifest \
  --base 0x11000000 --out generated
