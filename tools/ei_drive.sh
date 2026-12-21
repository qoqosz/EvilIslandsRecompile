#!/bin/bash
# Drive a running game step by step through TEST_INPUT follow mode.
#
#   tools/ei_drive.sh start [script]   launch in test mode (real input ignored),
#                                      optionally replaying an initial script
#   tools/ei_drive.sh cmd "+0 pointer 200 150" "+0.1 click left 0.3" ...
#                                      append commands ("+d" = d s from now)
#   tools/ei_drive.sh shot <name> [w:h:x:y]
#                                      save the next frame as <dir>/<name>.png
#                                      (optionally cropped) and print its path
#   tools/ei_drive.sh stop             kill the game started by `start`
#
# Pointer coordinates are window points: on a Retina host the 800x600 game
# is 400x300 points, so guest pixel (x, y) is pointer (x/2, y/2).
# State lives in $EI_DRIVE_DIR (default: $TMPDIR/ei_drive). Every command
# is also logged with its absolute time to $EI_DRIVE_DIR/replay.txt, so a
# session can be replayed later as a plain TEST_INPUT script.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
D="${EI_DRIVE_DIR:-${TMPDIR:-/tmp}/ei_drive}"
IN="$D/input.txt"
PIDF="$D/pid"
BUILD="${EI_BUILD_DIR:-$ROOT/build/release}"
[ "${BUILD#/}" = "$BUILD" ] && BUILD="$ROOT/$BUILD"

case "${1:-}" in
start)
  "$0" stop >/dev/null 2>&1
  # Keep earlier sessions' replays (replay-<start time>.txt); drop the rest.
  if [ -s "$D/replay.txt" ] && [ -f "$D/t0" ]; then
    mkdir -p "$D.replays"
    cp "$D/replay.txt" "$D.replays/replay-$(cut -d. -f1 "$D/t0").txt"
  fi
  rm -rf "$D"
  mkdir -p "$D/shots"
  if [ -n "${2:-}" ]; then cp "$2" "$IN"; else : > "$IN"; fi
  cd "$BUILD" || exit 1
  EVILISLANDS_BACKGROUND=1 EVILISLANDS_STARTUP_LOGOS=off EVILISLANDS_TEST_INPUT="$IN" EVILISLANDS_TEST_INPUT_FOLLOW=1 \
    EVILISLANDS_SHOT_DIR="$D/shots" nohup ./evilislands "$ROOT/original" > "$D/log.txt" 2>&1 &
  echo $! > "$PIDF"
  python3 -c 'import time; print(time.time())' > "$D/t0"
  if [ -n "${2:-}" ]; then grep -v '^\s*#' "$2" > "$D/replay.txt"; else : > "$D/replay.txt"; fi
  echo "started pid $(cat "$PIDF"), log $D/log.txt"
  ;;
cmd)
  shift
  now=$(python3 -c "import time; print(round(time.time() - float(open('$D/t0').read()), 2))")
  for c in "$@"; do
    echo "$c" >> "$IN"
    case "$c" in
      +*) python3 -c "import sys; d, rest = sys.argv[1][1:].split(' ', 1); print(f'{float(d) + $now:.2f} {rest}')" "$c" >> "$D/replay.txt";;
      *) echo "$c" >> "$D/replay.txt";;
    esac
  done
  ;;
shot)
  name="$2"
  rm -f "$D/shots/$name.bmp"
  echo "+0 shot $name" >> "$IN"
  for _ in $(seq 1 100); do [ -s "$D/shots/$name.bmp" ] && break; sleep 0.1; done
  sleep 0.2
  if [ ! -s "$D/shots/$name.bmp" ]; then echo "no frame (is the game running?)" >&2; exit 1; fi
  if [ -n "${3:-}" ]; then
    ffmpeg -loglevel error -y -i "$D/shots/$name.bmp" -vf "crop=$3" "$D/$name.png"
  else
    ffmpeg -loglevel error -y -i "$D/shots/$name.bmp" "$D/$name.png"
  fi
  echo "$D/$name.png"
  ;;
stop)
  if [ -f "$PIDF" ]; then
    P=$(cat "$PIDF")
    kill "$P" 2>/dev/null; sleep 1; kill -9 "$P" 2>/dev/null
    rm -f "$PIDF"
  fi
  pgrep -fl "evilislands $ROOT/original" || echo "stopped: no game process left"
  ;;
*)
  sed -n '2,15p' "$0"
  exit 1
  ;;
esac
