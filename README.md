<p align="center">
  <img src="resources/icon.png" width="200" alt="EI Recomp icon: a golden dragon with red scales">
</p>

<h1 align="center">EI Recomp</h1>

A native Apple Silicon (ARM64 macOS) recompilation of **Evil Islands** (2000).

The original 32-bit x86 game (`game.exe`, `2dintmmx.dll`, `3dfpfpu.dll`) is
statically lifted to C++ and compiled for arm64: no Wine, no Rosetta, no
emulator, no JIT. Windows, DirectX 7, DirectSound/Miles and Bink are
reimplemented on top of SDL3, SDL_GPU (Metal), CoreText and FFmpeg.

**Version 0.1** — early, but playable through the tutorial island and into
the first village.

## Screenshots

Captured from this build at 1280×800 with the game's original textures
(HD textures off).

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/main_menu.jpg" alt="Main menu: the signpost menu on a 3D island, with a forest, a hut, a bridge and the label Wersja 0.1"></td>
    <td width="50%"><img src="docs/screenshots/gipath_peaks.jpg" alt="Gipath's far peaks in daylight: grassy cliffs, the hero's portrait, the quest log and the minimap"></td>
  </tr>
  <tr>
    <td>The main menu, with this build's version label.</td>
    <td>Gipath, the far peaks (Odległe szczyty), day 63: the full HUD, the quest log, the minimap and a party of two.</td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/witch_camp.jpg" alt="Top-down view of a camp by the Witch's Cave: a well, a campfire, benches, trees and their shadows"></td>
    <td><img src="docs/screenshots/night.jpg" alt="The party at night in a dark blue forest, with the hero's portrait, the quest log and the minimap"></td>
  </tr>
  <tr>
    <td>By the Witch's Cave (Jaskinia Wiedźmy), day 59, the HUD hidden: object and terrain shadows.</td>
    <td>Night falls: the day and night cycle.</td>
  </tr>
</table>

## About the game

**Evil Islands: Curse of the Lost Soul** (Russian *Проклятые земли*,
Polish *Evil Islands: Klątwa Zagubionej Duszy*) is a 3D role-playing game
with a strong stealth side, developed by **Nival Interactive** and released
in 2000. It is the third game set in the world of Allods, after *Rage of
Mages* and *Rage of Mages II: Necromancer*. You play Zak, who wakes in
ruins on the island of Gipath with no memory, taken for the Chosen One of an
old prophecy, and fights, sneaks and talks his way across three islands to
find out who he is. There are no classes or character
levels: experience is spent on skills and attributes, and weapons, armour
and spell-holding wands are built in a crafting workshop from blueprints and
materials found in the world.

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
- Saves from further into Gipath load and play, with a party of two (the
  screenshots above come from saves on days 59 and 63).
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
- An addition to the original: "Resetuj umiejętności" on the skills screen
  (village shop, global map) frees the shown hero's spent experience, to
  spend again; V keeps the reset, X undoes it.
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
- Homebrew: `llvm@22`, `sdl3`, `freetype`, `fontconfig`, `glslang`,
  `spirv-cross`, `pkgconf`. FFmpeg is not taken from Homebrew: a minimal
  build is made from the `ffmpeg` submodule (Homebrew's `ffmpeg` is only
  used, optionally, as a command-line tool by `tools/ei_drive.sh`).
- Python 3 with a venv for the tools and checks:
  `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.
- The original game files copied into `original/`.

## Build

1. Get the two submodules, SwARc (pinned upstream commit `9170ecc`) and
   FFmpeg (tag `n9.1`), and apply this project's SwARc changes:

   ```sh
   git submodule update --init
   git -C SwARc apply ../patches/swarc-local.patch
   ```

2. Build the minimal FFmpeg (LGPL; only the Bink demuxer and decoders,
   MP3, IMA ADPCM and libswscale) into `build/ffmpeg/install`:

   ```sh
   tools/build_ffmpeg.sh
   ```

3. Build the lifter and lift your copy of the game into `generated/`:

   ```sh
   PKG_CONFIG_PATH="$PWD/build/ffmpeg/install/lib/pkgconfig" \
     cmake -S SwARc -B SwARc/out/build/debug -G Ninja -DCMAKE_BUILD_TYPE=Debug \
     -DRECOMP_LLVM_ROOT=/opt/homebrew/opt/llvm@22
   tools/relift.sh
   ```

4. Build the game (release, debug, or the app bundle):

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

Optional HD textures (off by default): download the fan-made
[HD Lands](https://hd-lands.gipat.ru/) pack, copy its `textures.res` and
`objtextures.res` into a folder named `hd` in the game folder, and set
`hd_textures = on`, or `terrain` for only its landscape. See [docs/settings.md](docs/settings.md#hd-textures).

Settings (resolution, fullscreen, frame cap, startup logos, debug switches) go in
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
  version label, the optional HD textures, the skill reset, the movies,
  the cursor hook, the shadow cache, and hand-written native replacements
  of hot floating-point routines that match the lifted code bit for bit:
  the transform-and-lighting pipeline (`src/tl/`), matrices and frustum
  tests (`src/fp/`) and the terrain's shadow ray. `game.manifest` and
  `tl.manifest` list what is replaced.
- `analysis/symbols/` holds function and jump-table catalogs (addresses and
  names, no code) that guide the lifter.

## Layout

| Path | Purpose |
|---|---|
| `original/` | Your game files (ignored) |
| `generated/` | Lifted C++ (ignored) |
| `SwARc/` | Lifter and runtime (submodule, upstream commit) + `patches/swarc-local.patch` |
| `ffmpeg/` | FFmpeg sources (submodule, tag `n9.1`), built by `tools/build_ffmpeg.sh` |
| `src/` | Game executable, native T&L |
| `runtime/` | DirectMusic shim |
| `analysis/` | Function catalogs and PE symbol tables |
| `tools/` | Checks, game driver, save-format helpers, ABI data |
| `resources/` | App icon (`icon.png`) |
| `docs/` | Status, settings, app bundle, crash report format, save formats, screenshots |
| `.agents/skills/` | Agent skills: `evil_islands_build` sets up, lifts and builds from scratch |

Working on the code with an AI agent: [AGENTS.md](AGENTS.md) describes the
repository and its workflows, and the `evil_islands_build` skill
([SKILL.md](.agents/skills/evil_islands_build/SKILL.md)) walks an agent
through a first build on a new Mac.

## Legal

Evil Islands: Curse of the Lost Soul © 2000 Nival Interactive. It was
published by 1C in Russia, by Fishtank Interactive in North America and by
Lemon Interactive in Poland. Evil Islands, Allods, Nival and all related
names, artwork, music and other assets belong to their respective owners.
This is an independent, non-commercial compatibility project; it is not
affiliated with or endorsed by Nival Interactive, 1C or any of the game's
publishers. It distributes no game files, code or assets: you need your own
copy of the game, and builds made from it are not to be shared (see the top
of this page). The screenshots in `docs/screenshots/` show the game's
artwork as this build renders it from a retail copy; they are here only
to illustrate the project, and that artwork belongs to its owners.

The code and documentation here are MIT-licensed (see [LICENSE](LICENSE)).
The app icon is original artwork, not taken from the game: it was generated
with Nano Banana 3 (Google Gemini) for this project. `resources/icon.png` is
released under the same MIT licence as the rest of the project.

Third-party code keeps its own licence. [SwARc](https://github.com/JTM-rootstorm/SwARc)
is MIT-licensed. The `.app` bundles SDL3 (zlib) and FFmpeg 9.1
(LGPL-2.1-or-later: the minimal build of the `ffmpeg` submodule, linked
dynamically, its source unmodified), among other Homebrew libraries.
`tools/data/win32_abi.tsv` is generated from mingw-w64's public import
definitions. `tools/eisave` and the save notes are original work.
