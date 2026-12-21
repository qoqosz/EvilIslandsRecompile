#!/bin/bash
# Build the minimal FFmpeg the game links, from the ffmpeg/ submodule
# (pinned at tag n9.1), into build/ffmpeg/install. Run it once before
# configuring the game, and again after moving the submodule's pin:
#   git submodule update --init ffmpeg && tools/build_ffmpeg.sh
#
# LGPL only (no --enable-gpl, no external libraries), shared, and only what
# SwARc uses:
#   - the bink demuxer and the bink, binkaudio_rdft and binkaudio_dct
#     decoders (binkw32 HLE: the intro and story movies);
#   - the mp3float decoder and the mpegaudio parser (Miles MP3 streams,
#     the music, and AIL_decompress_ASI for speech.res);
#   - libswscale (Bink frames to the surface's pixel format);
#   - the adpcm_ima_wav decoder, only as the reference SwARc's own IMA
#     ADPCM decoder is tested against (ctest audio_source).
# The build is out of tree, so the submodule stays clean. CMakeLists.txt
# finds the result through pkg-config and stops if it is missing.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/ffmpeg"
OBJ="$ROOT/build/ffmpeg/obj"
PREFIX="$ROOT/build/ffmpeg/install"

if [ ! -x "$SRC/configure" ]; then
  echo "error: $SRC is empty: run 'git submodule update --init ffmpeg' first" >&2
  exit 1
fi

rm -rf "$OBJ" "$PREFIX"
mkdir -p "$OBJ"
cd "$OBJ"
"$SRC/configure" \
  --prefix="$PREFIX" \
  --cc="${CC:-clang}" \
  --enable-shared --disable-static \
  --disable-everything --disable-autodetect \
  --disable-programs --disable-doc --disable-network \
  --disable-avdevice --disable-avfilter --disable-swresample \
  --enable-demuxer=bink \
  --enable-decoder=bink,binkaudio_rdft,binkaudio_dct,mp3float,adpcm_ima_wav \
  --enable-parser=mpegaudio \
  > "$ROOT/build/ffmpeg/configure.log" 2>&1
make -j "$(sysctl -n hw.ncpu)" > "$ROOT/build/ffmpeg/make.log" 2>&1
make install >> "$ROOT/build/ffmpeg/make.log" 2>&1
echo "FFmpeg $(cat "$SRC/RELEASE") installed in $PREFIX"
