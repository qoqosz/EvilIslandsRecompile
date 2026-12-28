# AGENTS.md: EI Recomp

A native Apple Silicon (arm64 macOS) static recompilation of **Evil Islands:
Curse of the Lost Soul** (Nival, 2000). The game's 32-bit x86 code
(`game.exe`, `2dintmmx.dll`, `3dfpfpu.dll`) is lifted to C++ by
[SwARc](https://github.com/JTM-rootstorm/SwARc) and compiled for arm64.
Windows, DirectDraw/Direct3D 7, DirectInput, DirectSound, Miles and Bink are
reimplemented as HLE (high-level emulation) handlers on SDL3, SDL_GPU
(Metal), CoreText and FFmpeg. There is no Wine, no Rosetta, no interpreter
and no JIT in the product.

This file is the map of the repository for coding agents. The user-facing
overview is [README.md](README.md), the step-by-step guide for people
[INSTALLATION.md](INSTALLATION.md); what works and what is next is
[docs/status.md](docs/status.md). For a first build on a new machine, follow
the skill [.agents/skills/evil-islands-build/SKILL.md](.agents/skills/evil-islands-build/SKILL.md).

## Rules

- Target native arm64 macOS. No Wine, Rosetta or JIT. Wine may only serve as
  a dev-time reference for how the original behaves.
- Lifter and runtime: SwARc, in `./SwARc` (MIT). Follow `SwARc/CLAUDE.md`,
  `SwARc/ARCHITECTURE.md` and `SwARc/platforms/win32/CLAUDE.md`.
- Never edit `generated/` by hand. Fix the lifter, or add a manifest override
  (`game.manifest`, `lifter.manifest`, `tl.manifest`), then re-lift.
- An unknown instruction or API must stop loudly, naming it. Never guess a
  behaviour, never add a silent fallback.
- Every lifter fix gets a test against Unicorn (`tools/test_*.py`) or SwARc's
  oracle tests (`SwARc/tests/x86`).
- Keep `docs/status.md` current: what works, what fails, the next step.
- Never commit game files, lifted code or builds: `original/`, `generated/`
  and `build/` are ignored. `SwARc/` and `ffmpeg/` are submodules: commit
  only a deliberate move of their pin, never changes inside them (SwARc's
  go into `patches/swarc-local.patch`). `PLAN.md`, `HANDOVER.md`, `local/` and
  `analysis/{ghidra_proj,export,swarc}/` are local working files and stay out
  of git as well (the Ghidra project embeds the game binary).
- Multiplayer (WSOCK32) is out of scope. Bink video is decoded with FFmpeg in
  SwARc's Bink HLE, not with a rewritten `binkw32.dll`.
- Every SwARc change is followed by a refresh of `patches/swarc-local.patch`
  (see [SwARc and the local patch](#swarc-and-the-local-patch)). SwARc changes
  are generic: nothing specific to Evil Islands goes into SwARc.
- After every game run, kill the `evilislands` process (and any lldb
  inferior) you started. Do not leave windows open.
- Game runs in tests use a temporary data directory (`XDG_DATA_HOME`), never
  the user's own saves and settings. Copy the user's data dir if a run needs
  their saves.
- Commit messages are plain, with no co-author trailers. Commit only when
  asked.

## Quick reference

```sh
git submodule update --init                                # SwARc + ffmpeg at their pins
git -C SwARc apply ../patches/swarc-local.patch            # once, on a clean SwARc
tools/build_ffmpeg.sh                                      # minimal FFmpeg → build/ffmpeg/install
tools/relift.sh                                            # re-lift into generated/
cmake --preset release && cmake --build --preset release   # build/release/evilislands
cmake --preset debug   && cmake --build --preset debug     # build/debug/evilislands
cmake --build --preset app                                 # build/release/Evil Islands.app
cmake --build --preset dmg                                 # build/release/Evil Islands <ver>.dmg
(cd build/release && ./evilislands ../../original)         # run
tools/run_checks.sh [--debug] [--no-game]                  # regression checks
(cd build/release && ctest)                                # SwARc and project unit tests
build/release/evilislands --settings                       # settings in effect
```

Dependencies (Homebrew): `cmake ninja pkgconf llvm@22 sdl3 freetype
fontconfig glslang spirv-cross` (Homebrew's `ffmpeg` only as a CLI for
`tools/ei_drive.sh`; the game links the submodule's build); Python 3 with `.venv` from `requirements.txt`
(capstone, numpy, pefile, pillow, unicorn).

## Supported game build

Only the Polish retail release, version 1.06, is supported:

```
game.exe  SHA-256 8ed3f9a500d84d822bd311b74b1b49d5cd16dd12d3502c27d7667957311036c1  (3,825,725 bytes)
```

All addresses in the manifests, catalogs, `src/` and the docs are for this
build. Other releases have different addresses and do not work yet. The
game's UI text is Polish (menu: NOWA GRA, WCZYTAJ GRĘ, OPCJE, WYJŚCIE).

## Repository layout

| Path | In git | What it is |
|---|---|---|
| `CMakeLists.txt` | yes | Top-level build: adds SwARc as a subdirectory, the lifted objects (`ei_lifted`), the `evilislands` executable, the `app` and `dmg` targets. The project version lives here (`project(... VERSION 1.0)`). |
| `CMakePresets.json` | yes | `debug` (-O0 -g) and `release` (RelWithDebInfo) into `build/<preset>`; build presets `app` and `dmg`. Sets `RECOMP_LLVM_ROOT=/opt/homebrew/opt/llvm@22`. |
| `game.manifest` | yes | Lift overrides for `game.exe` (native replacements in `src/`). |
| `lifter.manifest` | yes | Lift overrides read for `2dintmmx.dll` (currently none). |
| `tl.manifest` | yes | Lift overrides for `3dfpfpu.dll` (native T&L in `src/tl/`). |
| `src/` | yes | The game executable's own code (see [src/](#src)). |
| `runtime/dmusic.cpp` | yes | `recomp_dmusic`: a minimal DirectMusic CoClass; the game only probes for it. |
| `cmake/` | yes | `make_app_bundle.py` (self-contained, ad-hoc signed `.app`), `make_dmg.py`, `extract_icon.py` (`.icns` from a PNG or a PE's icon). |
| `analysis/symbols/{game,2dintmmx,3dfpfpu}/` | yes | Lifter input from Ghidra and the PE headers: `functions.tsv` (function catalog; also names addresses in crash reports), `jumptables.tsv`, `imports.tsv`, `exports.tsv`, `pe_info.txt`. Addresses and names only, no code. |
| `analysis/imports.txt` | yes | Every import of the three binaries, by DLL. |
| `patches/swarc-local.patch` | yes | All of this project's changes to SwARc, as a diff against the pinned commit. |
| `tools/` | yes | Lift script, check runner, game driver, Unicorn tests, ABI audit data, save-format readers (see [tools/](#tools)). |
| `tests/input/` | yes | Scripted input (`TEST_INPUT` format) for the tutorial checks. |
| `docs/` | yes | `status.md`, `settings.md`, `app_bundle.md`, `crash_reports.md`, `save_format.md`, `screenshots/`. |
| `README.md`, `INSTALLATION.md` | yes | The project's front page (keep it compact) and the installation guide for people. Installation steps live only in INSTALLATION.md (and, for agents, the skill); keep the two in step. |
| `resources/icon.png` | yes | The app icon (original artwork, MIT). |
| `.agents/skills/` | yes | Agent skills; `evil-islands-build` covers setup, lift and build. |
| `original/` | no | The user's game folder (`game.exe`, DLLs, `res/`, `maps/`, `movies/`, `stream/`, ...). `EI_GAME_DIR` points here in dev builds. |
| `generated/` | no | Lifted C++ (`gen_NNN.cpp`, about 90 files, ~160 MB). Output of `tools/relift.sh`. |
| `SwARc/` | submodule | SwARc at upstream commit `9170ecc` (`ignore = dirty`), with the local patch applied in the working tree; `SwARc/out/build/debug` holds the standalone build with `recomp_lift`. |
| `ffmpeg/` | submodule | FFmpeg at tag `n9.1` (shallow). Never built in place: `tools/build_ffmpeg.sh` builds it out of tree. |
| `tools/build_ffmpeg.sh` | yes | Builds the minimal LGPL FFmpeg (Bink demuxer and decoders, MP3, IMA ADPCM, libswscale) into `build/ffmpeg/install`. `CMakeLists.txt` points pkg-config there (`EI_FFMPEG_PREFIX`) and stops if it is missing or if FFmpeg resolves anywhere else. |
| `build/` | no | `build/release`, `build/debug`, `build/ffmpeg/{obj,install}`. |
| `.venv/` | no | Python venv for the tools. |
| `local/`, `PLAN.md`, `HANDOVER.md` | no (`.git/info/exclude` or `.gitignore`) | Local working notes and machine-specific references (`local/original_plan_and_references.md`: the original phased plan). |

## How the pieces fit

```
original/game.exe, 2dintmmx.dll, 3dfpfpu.dll
  + analysis/symbols/*   (Ghidra function catalog and jump tables)
  + *.manifest           (entries, names, replacements)
        │  tools/relift.sh → SwARc recomp_lift
        ▼
generated/gen_*.cpp      (one C++ function f_<VA> per guest function)
        │  CMake: recomp_add_lifted(ei_lifted generated/)
        ▼
evilislands = src/*.cpp + ei_lifted objects
            + SwARc runtime: recomp_win32, recomp_d3d7, recomp_dsound,
              recomp_dinput, recomp_mss32, recomp_bink, recomp_dmusic
        │  run: evilislands <game folder>
        ▼
recomp::RunProcess maps game.exe into a 4 GiB guest arena, loads the two
lifted DLLs (2dintmmx.dll at its preferred base, 3dfpfpu.dll moved to
0x11000000), answers every other import with HLE handlers, and calls the
lifted entry point.
```

- **Lifting.** `recomp_lift` decodes with Zydis and emits C++ with exact
  integer flags and exact 80-bit x87 on SoftFloat. Each function becomes
  `f_<VA>(Ctx&)`; indirect calls go through a dispatch table. Code reached
  at run time that was not lifted is a fatal error naming the VA: add an
  `entry` to the manifest and re-lift.
- **The three binaries.** `game.exe` holds the game. `2dintmmx.dll`
  (`GetGraphicsProcessor`) is the 2D blitter, MMX code. `3dfpfpu.dll`
  (`GetTLPipeline`) is the software transform and lighting, heavy x87. Both
  DLLs share the preferred base 0x10000000, so `3dfpfpu.dll` is lifted and
  loaded at 0x11000000: its VAs in `tl.manifest` are preferred-base VAs, and
  its functions are named `f_<VA + 0x01000000>`.
- **x87 modes.** The game's own code runs with control word 0x0E7F (53-bit
  precision, round toward zero); `3dfpfpu.dll` runs with 0x027F (53-bit,
  round to nearest). Native replacements depend on this.
- **Process setup** (`src/main.cpp`): the guest install path is
  `C:\Program Files (x86)\Evil Islands`; registry keys under
  `HKLM\Software\Nival Interactive\EvilIslands\Path Settings` point there;
  `drive_c/` gets standard folders and two 4 KB files, because the game
  seeds its RNG from a scan of `C:\` and loops without them; the offered
  display modes run from 800x600 to 2560x1440 (4:3 and widescreen); frames
  are capped at 60 and paced to the display.
- **The install overlay.** `<data dir>/install/` is read before the game
  folder and takes the game's writes: saves (`install/saves/`), config,
  the patched `res/texts.res` with the version label, and the linked HD
  `res/textures.res`. The game folder itself is never written.

## src/

| File | What it does |
|---|---|
| `main.cpp` | Entry point. `--version`, `--dump-hle` (handler table for `check_hle_abi.py`), `--settings`. Builds the `GameConfig` (paths, registry, display modes, fullscreen, cursor and movie hooks, lifted DLLs), provisions `drive_c`, patches the version label, sets up HD textures, calls `RunProcess`. |
| `game_dir.cpp/.h` | Finds the game folder (argument, `GAME_DIR` setting, the remembered folder, `Evil Islands` or `original` next to the app, the source tree's `original/`, else a folder picker) and the per-user data dir (`~/Library/Application Support/evilislands`, or `$XDG_DATA_HOME/evilislands`). Start-up error dialogs. |
| `version_patch.cpp/.h` | Adds "Recomp: 1.0" (`EI_VERSION`) under the original "Wersja 1.06" in the main menu, through a patched copy of `res/texts.res` in the install overlay. |
| `ei_version.h.in` | Generated header: version and git hash (`-dirty` with uncommitted changes) for the label and crash reports. |
| `hd_textures.cpp/.h` | Optional HD Lands pack: merges `<game>/hd/{textures,objtextures}.res` with the game's own into `<data dir>/hd/textures.res` and links it into the overlay. Setting `HD_TEXTURES` = off, terrain or on. |
| `ei_cursor.cpp/.h`, `ei_cursor_pixels.h` | Shows the game's cursor images with the host (OS) cursor, so the pointer moves at display rate; replaces `DrawCursor` (0x5E54A0). The pixel rule is unit-tested by `tools/test_ei_cursor.py`. |
| `movies.cpp/.h` | Full-screen movies: replaces `PlayMovieList` (0x458270); the setting that leaves out the two start-up logos; places movies taller than the screen, the loading screens (4:3, black around) and save previews. |
| `widescreen.cpp/.h` | Screens wider than 4:3 without stretching: a wider view, the UI in the middle, the game screen's side panels at the edges (figures, texts, tooltips, mouse), dialog backdrops, camp screens with black sides, edge scrolling. Its header comment explains the coordinates. |
| `skill_reset.cpp` | "Resetuj umiejętności" on the skills screen: replaces `DrawSkillsPanel` (0x6261A0) and `PressSkillsPanel` (0x626920). |
| `shadow_cache.cpp` | Object shadows redrawn only when they would look different; replaces `DrawShadow` (0x51CE60). Setting `SHADOW_CACHE`. |
| `draw_depth.cpp` | Fixes a crash of the original game: NaN draw depths broke the draw-list sort; wraps `ListForDraw` (0x56A990). |
| `spell_slot_item.cpp` | Fixes a bug of the original game: a wand among a hero's spells was copied to the inventory on every press; replaces `RemoveQuickItem` (0x660C30). |
| `terrain_shadow.cpp` | The terrain's self-shadowing ray (`TerrainShadowRay`, 0x6C92C0), native and exact. |
| `fp/fp_matrix.cpp`, `fp/fp_frustum.cpp`, `fp/fp.h` | Native, bit-exact matrix multiply, quaternion to matrix, matrix-stack push and the frustum box test from `game.exe`. |
| `fp/fp_object_cells.cpp` | The map cells an object stands on (`ObjectCells`, 0x5B6A80), native and exact: part of every map load. |
| `tl/tl.h`, `tl/tl_run.cpp` | Native replacements of the hot `3dfpfpu.dll` vtable slots (9, 14, 18, 34, 35, 38, 40), and `Run`, which picks native or lifted code and implements the checked mode. |
| `tl/tl_slot*.cpp`, `tl/tl_transform.cpp` | One file per replaced T&L loop. |

All native floating-point replacements (`src/fp/`, `src/tl/`,
`terrain_shadow.cpp`) are listed in `EI_TL_SOURCES` in `CMakeLists.txt` and
built with `RECOMP_X87_FP_FLAGS` (no FMA contraction, no fast-math). They
keep the guest's operation order operand by operand, so their results equal
the lifted x87 code bit for bit, and they hand any case that argument does
not cover (non-finite values, zero divisors) back to the lifted body.
`EVILISLANDS_TL_CHECK=1` runs every call both ways and reports differences;
`EVILISLANDS_TL_NATIVE=0` runs only the lifted bodies. `tools/fp_expr.py`
writes the float arithmetic of a straight x87 stretch as C++ to start a new
replacement; `tools/check_fp_native.py` checks them in play.

## tools/

| Tool | Use |
|---|---|
| `relift.sh` | Builds `recomp_lift` and re-lifts the three binaries into `generated/`. |
| `build_ffmpeg.sh` | Builds the minimal FFmpeg from the submodule. |
| `run_checks.sh` | All regression checks (see [Tests and checks](#tests-and-checks)). |
| `ei_drive.sh` | Drives a running game interactively (see [Driving the game by hand](#driving-the-game-by-hand)). |
| `check_*.py`, `test_*.py` | One regression check or oracle test each; the docstring says what and how. |
| `fp_expr.py` | Turns a straight x87 stretch of the game into C++ for a native replacement. |
| `gen_win32_abi.py`, `data/win32_abi*.tsv` | Ground truth for the HLE calling-convention audit. |
| `audit_callsites.py` | Call-site evidence (`add esp, N`) of each import's convention. |
| `imports.py` | Imports, sections and stats of the binaries in `original/`. |
| `ExportCatalog.java` | Ghidra post-script: function catalog and imports as JSON. |
| `eisave/` | Readers for the save container, its LZ codec and tagged trees. |
| `make_icon.py` | Made `resources/icon.png` from the earlier artwork `icon.jpeg`, no longer in the repository; the current icon is used as it is. |

## Manifests

One directive per line, `<kind> <VA hex> [name]`, `#` comments. Each
`--module` in `tools/relift.sh` takes its own manifest; `lifter.manifest`
is used for `2dintmmx.dll`, so game-specific entries go in `game.manifest`
and T&L ones in `tl.manifest` (VAs at the DLL's preferred base, 0x10000000).

| Directive | Effect |
|---|---|
| `entry <va> [name]` | Lift a function the catalog missed (reached only through pointers). |
| `name <va> <name>` | Name a function (crash reports, generated code). |
| `replace <va> <name>` | Emit the body as `f_<VA>_lifted`; the project defines `f_<VA>` in `recomp::gen` (in `src/`), which may call the lifted body. |
| `native <va> <name>` | Bind a shared native library function (`recomp::native::<name>`). |
| `host <va> <symbol>` | The platform module defines the replacement (middleware fixes). |
| `resume <va>`, `setjmp <va>` | Non-local exits: SEH continuations, setjmp/longjmp. |
| `probe <va> [name]` | Lift it as an entry that calls `recomp::Probe` first (dev-time logging). |

To replace a function natively: add `replace` to the right manifest, re-lift,
define `f_<VA>` in a new or existing `src/` file, add the file to the
`evilislands` sources (and to `EI_TL_SOURCES` if it is floating-point
code), and add a check that compares it with `f_<VA>_lifted`.

## SwARc and the local patch

`SwARc/` is a submodule of https://github.com/JTM-rootstorm/SwARc pinned at
upstream commit `9170ecc`, with `patches/swarc-local.patch` applied in its
working tree (`.gitmodules` sets `ignore = dirty`, so the applied patch does
not show in `git status`; `git -C SwARc diff` does). The top-level CMake adds
it with `add_subdirectory`, so building the game builds the runtime too. A
second, standalone SwARc build in `SwARc/out/build/debug` provides the
lifter `recomp_lift` (`tools/relift.sh` builds it if needed).

SwARc layout as used here: `src/runtime` (base: guest memory, settings, log,
pacing, `gfx/` on SDL_GPU, `audio/`), `src/x86` (the x86 core: `Ctx`,
dispatch, x87 on SoftFloat, MMX, HLE, crash reports), `tools/lifter_x86`
(`recomp_lift`), `tools/ghidra` (`ExportFunctions.java`,
`ExportJumpTables.java`), `platforms/win32/src/win32` (the Win32 module: one
`.cpp` per DLL or area, such as `kernel32*.cpp`, `user32_*.cpp`,
`gdi32.cpp`, `ddraw.cpp`, `d3d7.cpp`, `dinput.cpp`, `dsound.cpp`,
`mss32.cpp`, `binkw32.cpp`, `riched20.cpp`, `winmm_mmio.cpp`), and the tests in `tests/`
and `platforms/win32/tests/`.

The patch (98 files) adds or fixes, all of it generic: the old
`dinput.dll` (DirectX 7) interface, DirectDraw 2/3/4/7 and Direct3D 7
behaviour (state blocks record deltas), GDI text and DC state, Miles (MP3
ASI codec, IMA ADPCM WAVs, `AIL_decompress_ASI`), winmm `mmio*`, Bink calls,
MMX lifting, the RichEdit control (RTF text), presentation (window scale, fullscreen, frame pacing on the
display clock), the host cursor, the settings system, crash reports, and
their tests.

Working on SwARc:

1. Edit in `SwARc/`. Handlers are registered with `HLE(dll, Name, nargs)` in
   the library of the DLL that exports them. Add a test under
   `SwARc/tests/` or `SwARc/platforms/win32/tests/`.
2. Build and test: `cmake --build --preset release && (cd build/release &&
   ctest)`. A lifter change also needs `tools/relift.sh` and a rebuild.
3. New HLE functions: `tools/check_hle_abi.py` compares every handler's
   calling convention (stdcall argument bytes or cdecl) with
   `tools/data/win32_abi.tsv` (mingw-w64) and `win32_abi_extra.tsv`
   (hand-checked rows that cite their evidence). `tools/audit_callsites.py`
   gives call-site evidence from the game's binaries.
4. Refresh the patch. New files in SwARc are kept intent-to-add, so
   `git diff` includes them:

   ```sh
   git -C SwARc add -N <new files>
   git -C SwARc diff > patches/swarc-local.patch
   ```

Moving the SwARc pin to a newer upstream commit: save local work into the
patch first, then `git -C SwARc stash -u` (or a clean checkout),
`git -C SwARc fetch origin <commit>`, `git -C SwARc checkout <commit>`,
reapply the patch (fix and regenerate it where it no longer applies),
re-lift, rebuild, run `ctest` and `tools/run_checks.sh`, and commit the new
gitlink (`git add SwARc`) together with the refreshed patch. Moving the
FFmpeg pin is the same without a patch: check out the new tag in `ffmpeg/`,
run `tools/build_ffmpeg.sh`, reconfigure, test, `git add ffmpeg`.

## Settings, data and logs

- The data dir is `~/Library/Application Support/evilislands/`
  (`$XDG_DATA_HOME/evilislands/` when that is set; the checks rely on it).
  It holds `evilislands.ini` (settings), `evilislands.log`, `registry.txt`
  (the guest registry, where the game keeps its options), `drive_c/` (the
  guest `C:`), `install/` (the overlay, with `saves/`), `hd/` (merged HD
  textures), `crashes/`, and `checks/` (saves frozen for manual checks).
- Every setting is declared with `recomp::DeclareSettings` (in `src/` or
  SwARc), shows up in `evilislands --settings` and in the commented
  `evilislands.ini` written on first start, and is overridden by the
  environment variable `EVILISLANDS_<NAME>`. `tools/check_settings.py`
  checks that each one is declared. Details: [docs/settings.md](docs/settings.md).
- Useful ones while developing: `RESOLUTION=1280x800`, `STARTUP_LOGOS=off`,
  `HD_TEXTURES`, `FULLSCREEN=window|desktop|exclusive`, `BACKGROUND=1`
  (windowed, ignores the real mouse and keyboard), `SHOT_DIR`,
  `SHOT_EVERY`, `TRACE`/`TRACE_FILTER`, `WATCHDOG_SECS`, `FPS_REPORT`,
  `AUDIO_DUMP`, `TL_CHECK`, `TL_NATIVE`, `TEST_INPUT`, `TEST_INPUT_FOLLOW`.
- Crash reports (`<data dir>/crashes/`): the last 256 Windows calls, the
  first fault with guest registers and stack, function names from
  `analysis/symbols/*/functions.tsv`, and a host backtrace. Format:
  [docs/crash_reports.md](docs/crash_reports.md).

## Tests and checks

- `tools/run_checks.sh` runs, in order, the instant checks (no game):
  `test_mmx.py` and `test_fild_copy.py` (lifted code against Unicorn),
  `test_ei_cursor.py`, `check_hle.py` (every import has a handler),
  `check_unimplemented.py` (unlifted instruction sites stay unreachable),
  `check_hle_abi.py`, `check_settings.py`, `eisave/check_formats.py`; then
  the game checks, each of which launches the game with a temp data dir,
  scripted input and screenshots: `check_exit`, `check_music`,
  `check_cursor`, `check_gdi_text`, `check_scene_render`, `check_hero_move`,
  `check_spells_save`, `check_camera_volume`, `check_text_descenders`,
  `check_keymap`, `check_host_cursor`, `check_responsive`, `check_version`,
  `check_save_name`, `check_hd_textures`, `check_skill_reset`,
  `check_spell_slot_wand`,
  `check_shadows`, `check_antialias`, `check_color32`, `check_fp_native`,
  `check_options`, `check_movies`, `check_credits`, `check_widescreen`,
  `check_portrait`; and `check_app_bundle` when the `.app`
  exists. `--no-game` runs only the instant ones.
- Run game checks one at a time; several games at once starve each other
  of frames and fail screenshot checks.
- `tools/check_village.py` is manual (not in the runner): it loads a frozen
  quicksave from `<data dir>/checks/village/` and its route needs
  re-recording.
- `ctest` in a build dir runs SwARc's unit and oracle tests plus the
  project's. The `pacing` test is known to be flaky under load.
- New behaviour gets a check: copy the pattern of an existing
  `tools/check_*.py` (temp `XDG_DATA_HOME`, `EVILISLANDS_BACKGROUND=1`,
  `TEST_INPUT`, `SHOT_DIR`, pixel tests on the BMP shots), and add it to
  `tools/run_checks.sh`.

## Driving the game by hand

`tools/ei_drive.sh` keeps a game running in test mode and feeds it input:

```sh
export XDG_DATA_HOME=$(mktemp -d)        # or a copy of the user's data dir
export EVILISLANDS_RESOLUTION=1280x800
tools/ei_drive.sh start [script]         # launch; optional initial script
tools/ei_drive.sh cmd "+0 pointer 340 162" "+0.3 click left 0.3"
tools/ei_drive.sh shot menu              # saves and prints <dir>/menu.png
tools/ei_drive.sh stop                   # always stop it when done
```

`TEST_INPUT` lines are `<seconds> <command> ...` (`+<seconds>` relative in
follow mode): `pointer X Y`, `move DX DY` (relative), `click [left|right]
[HOLD]`, `doubleclick [left|right]`, `wheel up|down`, `key NAME [HOLD]` (SDL key names, `_` for
spaces: `Page_Up`, `Left_Alt`), `text UTF8`, `shot NAME`. Pointer
coordinates are window points: on a Retina Mac a guest pixel (x, y) is
pointer (x/2, y/2). Every command is logged with its time in
`$EI_DRIVE_DIR/replay.txt`, which replays as a plain `TEST_INPUT` script,
the way new checks are made.

## Debugging

- A stop at an unknown VA: the function is missing from the catalog; add
  `entry <va>` to the module's manifest and re-lift.
- An unimplemented API stops with its DLL and name: implement it in SwARc
  (with a test and an ABI row), never as a silent stub.
- Behaviour differs from the original: compare with the original game under
  Wine (dev-time only), trace with `EVILISLANDS_TRACE`, and for native code
  run with `EVILISLANDS_TL_CHECK=1` or `EVILISLANDS_TL_NATIVE=0`.
- The game's catalogs (`functions.tsv`) give names for addresses; Ghidra
  can be pointed at `original/` again with SwARc's `tools/ghidra` scripts if
  a catalog needs regenerating.
- `lldb build/debug/evilislands -- ../../original` for host crashes; the
  crash report's host backtrace is usually enough.
- Save files: `tools/eisave/` reads the save container, its LZ codec and the
  tagged trees ([docs/save_format.md](docs/save_format.md)).
