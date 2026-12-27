#!/bin/bash
# Run the regression checks.
#   tools/run_checks.sh [--release|--debug] [--no-game]
# Default --release (build/release/); --debug uses build/debug/. --build-rel is
# an alias of --release. EI_BUILD_DIR=<dir> picks any other build dir.
# --no-game skips the slower checks that launch the game.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="${EI_BUILD_DIR:-build/release}"
GAME=1
for a in "$@"; do
  case "$a" in
    --release|--build-rel) BUILD="build/release" ;;
    --debug) BUILD="build/debug" ;;
    --no-game) GAME=0 ;;
    *) echo "usage: $0 [--release|--debug] [--no-game]" >&2; exit 2 ;;
  esac
done
export EI_BUILD_DIR="$BUILD"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY=python3
cd "$ROOT" || exit 1

fail=0
run() {
  echo "=== $*"
  "$@" || { echo "FAILED: $*"; fail=1; }
}
run "$PY" tools/test_mmx.py
run "$PY" tools/test_fild_copy.py
run python3 tools/test_ei_cursor.py
run python3 tools/check_hle.py
run python3 tools/check_unimplemented.py
run python3 tools/check_hle_abi.py
run python3 tools/check_settings.py
run "$PY" tools/eisave/check_formats.py
if [ "$GAME" = 1 ]; then
  for c in check_exit check_music check_cursor check_gdi_text check_scene_render \
           check_hero_move check_spells_save check_camera_volume \
           check_text_descenders check_keymap check_host_cursor check_responsive \
           check_version check_save_name check_hd_textures \
           check_skill_reset check_spell_slot_wand check_shadows check_antialias \
           check_color32 check_fp_native check_options check_movies \
           check_credits check_widescreen check_portrait; do
    run "$PY" "tools/$c.py"
  done
fi
# The app bundle is checked when it has been built (--target app).
if [ "$GAME" = 1 ] && [ -d "$BUILD/Evil Islands.app" ]; then
  run "$PY" tools/check_app_bundle.py
fi
exit $fail
