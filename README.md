# EI Recomp

A native Apple Silicon (ARM64 macOS) recompilation of **Evil Islands** (2000).

The original 32-bit x86 game (`game.exe`, `2dintmmx.dll`, `3dfpfpu.dll`) is
statically lifted to C++ and compiled for arm64: no Wine, no Rosetta, no
emulator, no JIT. Windows, DirectX 7, DirectSound/Miles and Bink are
reimplemented on top of SDL3, SDL_GPU (Metal), CoreText and FFmpeg.

**Version 0.1** — early, but playable through the tutorial island and into
the first village.

**You need your own copy of the game.** This repository contains no game
files, no game code and no game assets; `original/` and `generated/` are
gitignored.

A build (the binary, the `.app`, the `.dmg`) contains no game assets
either: it reads `game.exe`, its DLLs and every data file (maps, sounds,
videos, texts) from your game folder at run time, and does not start
without them. It does contain the game's program code: the x86 code of
`game.exe`, `2dintmmx.dll` and `3dfpfpu.dll`, translated function by
function into C++ and compiled for arm64. That translated code is still
the game's code, owned by its rights holders, so keep builds to your own
Macs and do not share them; anyone else builds their own from their own
copy.

The supported release is the Polish retail `game.exe`:

```
SHA-256 8ed3f9a500d84d822bd311b74b1b49d5cd16dd12d3502c27d7667957311036c1
```

Addresses differ between releases, so other versions do not work yet.

## What works

- Boots from a clean profile, intro video, main menu, options, new game.
- The tutorial island: walking, running, camera, combat, looting, spells,
  dialogue with voice, quick save/load and named saves; entering the village.
- Any resolution the game accepts (4:3 and widescreen, up to your desktop
  size), sharp on Retina, desktop fullscreen (Cmd+F, Ctrl+Cmd+F or
  Alt+Enter toggles it); `resolution = 1280x800` in the settings file (or
  `EVILISLANDS_RESOLUTION=1280x800`) sets it.
- Frames timed to the display's refreshes (60 Hz and 120 Hz ProMotion), so
  motion does not judder.
- A system cursor drawn from the game's own cursor images, so the pointer
  follows the mouse at display rate; the window stays responsive while
  levels load.
- Music, sound effects and speech (WAV, IMA ADPCM, MP3) through FFmpeg.
- Key remapping, text with proper descenders, the version label "Wersja 0.1"
  in the main menu.
- A self-contained `Evil Islands.app` with its own icon, and a `.dmg` to
  install it from.
- Crash reports that explain themselves: the last 256 Windows calls, the
  first fault with the game's registers and stack, named functions, a full
  host backtrace (`~/Library/Application Support/evilislands/crashes/`).

Not yet: the rest of the campaign is untested, the inventory, trade and
character screens have not been checked, and multiplayer (WSOCK32) is not
supported. See [docs/status.md](docs/status.md) for the details.

## Requirements

- An Apple Silicon Mac.
- Xcode command line tools, CMake 3.25+, Ninja.
- Homebrew: `llvm@22`, `sdl3`, `ffmpeg`, `freetype`, `fontconfig`,
  `glslang`, `spirv-cross`.
- Python 3 with a venv for the tools and checks:
  `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.
- The original game files copied into `original/`.

## Build

1. Get SwARc at the pinned commit and apply this project's changes:

   ```sh
   git clone https://github.com/JTM-rootstorm/SwARc SwARc
   git -C SwARc checkout 9170ecc
   git -C SwARc apply ../patches/swarc-local.patch
   ```

2. Build the lifter and lift your copy of the game into `generated/`:

   ```sh
   cmake -S SwARc -B SwARc/out/build/debug -G Ninja -DCMAKE_BUILD_TYPE=Debug \
     -DRECOMP_LLVM_ROOT=/opt/homebrew/opt/llvm@22
   tools/relift.sh
   ```

3. Build the game (release, debug, or the app bundle):

   ```sh
   cmake --preset release && cmake --build --preset release   # build/release
   cmake --preset debug   && cmake --build --preset debug     # build/debug
   cmake --build --preset app       # build/release/Evil Islands.app
   cmake --build --preset dmg       # build/release/Evil Islands <version>.dmg
   ```

## Run

```sh
cd build/release && ./evilislands ../../original
```

The app finds the game folder from its argument, the `game_dir` setting, a
remembered folder, a folder named `Evil Islands` or `original` next to the
app, or asks for it. Saves and settings live in
`~/Library/Application Support/evilislands/`. See
[docs/app_bundle.md](docs/app_bundle.md).

Settings (resolution, fullscreen, frame cap, debug switches) go in
`~/Library/Application Support/evilislands/evilislands.ini`, written on the
first start with every setting commented out and explained; an environment
variable `EVILISLANDS_<NAME>` overrides the file. `evilislands --settings`
shows what is in effect. See [docs/settings.md](docs/settings.md).

## Tests

```sh
tools/run_checks.sh            # everything, against build/release
tools/run_checks.sh --debug    # against build/debug
tools/run_checks.sh --no-game  # the instant checks only
(cd build/release && ctest)    # unit tests (SwARc and this project)
```

The checks compare the lifted MMX code against Unicorn, audit every
emulated Windows function's calling convention against mingw-w64 and the
game's own call sites, round-trip the save formats, and drive the game with
scripted input to check exit, music, cursors, text, rendering, movement,
spells, camera, key remapping, loading responsiveness and the version label.
Game runs use a temporary data directory, never your own.

## How it works

- [SwARc](https://github.com/JTM-rootstorm/SwARc) (MIT) lifts x86 PE images
  to C++ (exact integer flags, exact 80-bit x87 on SoftFloat), runs them in
  a guest address space and reimplements Win32/DirectX as HLE handlers.
- `patches/swarc-local.patch` carries this project's SwARc changes, all
  generic (nothing game-specific): DirectInput, DirectMusic, GDI text,
  D3D7 fixes, Miles MP3/ADPCM, MMX lifting, presentation and fullscreen,
  host cursor, crash reports.
- `src/` is the game executable: configuration, the game folder, the
  version label, the cursor hook, and hand-written native replacements of
  the game's transform-and-lighting routines (`src/tl/`).
- `analysis/symbols/` holds function and jump-table catalogs (addresses and
  names, no code) that guide the lifter.

## Layout

| Path | Purpose |
|---|---|
| `original/` | Your game files (ignored) |
| `generated/` | Lifted C++ (ignored) |
| `SwARc/` | Lifter and runtime clone (ignored) + `patches/swarc-local.patch` |
| `src/` | Game executable, native T&L |
| `runtime/` | DirectMusic shim |
| `analysis/` | Function catalogs and PE symbol tables |
| `tools/` | Checks, game driver, save-format helpers, ABI data |
| `resources/` | App icon (`icon.png`) and its artwork |
| `docs/` | Status, settings, app bundle, crash report format, save formats |

## License and legal

The code and documentation here are MIT-licensed (see [LICENSE](LICENSE)).
The app icon artwork (`resources/icon.jpeg`) was generated with Google
Gemini; `resources/icon.png` is made from it by `tools/make_icon.py`.

Evil Islands is © its respective rights holders; this is an independent,
non-commercial compatibility project and distributes no original game files
or assets. SwARc is MIT-licensed. `tools/data/win32_abi.tsv` is generated
from mingw-w64's public import definitions. `tools/eisave` and the save
notes are original work.
