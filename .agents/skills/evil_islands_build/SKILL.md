---
name: evil_islands_build
description: Set up a Mac and build EI Recomp (the native arm64 macOS recompilation of Evil Islands, 2000) from scratch, from the user's own copy of the game. It covers the toolchain, the SwARc and FFmpeg submodules, the game files, lifting game.exe and its DLLs with SwARc, building and checking the game, and the .app. Use when asked to build, set up, install, lift, relift, compile, package or run Evil Islands / EI Recomp on a Mac, after a fresh clone, or when a build of this repository fails.
---

# Build Evil Islands (EI Recomp) on a Mac

EI Recomp lifts the 32-bit x86 code of the game (`game.exe`, `2dintmmx.dll`,
`3dfpfpu.dll`) to C++ with SwARc and compiles it for arm64. The repository
holds no game files and no lifted code: both come from the user's own copy
of the game, on their machine. The repository map is in `AGENTS.md`; read
it if you will change code, not only build it. `INSTALLATION.md` is the
same procedure written for people: point the user to it, and keep both in
step when a step changes.

Work from the repository root. Run each phase in order, check its result
before going on, and stop and report as soon as a check fails. Do not guess
around a failure.

## Ground rules

- The user supplies the game. Never download it, look for copies online or
  take files from anywhere the user did not point you to.
- Never commit, upload or share `original/`, `generated/`, `build/` or a
  built `.app`/`.dmg`. A build contains the game's translated code, so it
  stays on the user's own Macs.
- Never edit `generated/` by hand, and never patch a game binary.
- Kill every game process you start when you are done with it.
- Long steps: the lift takes minutes, and the first game build compiles
  ~90 large generated files (about 25 CPU-minutes, so 3 to 6 minutes on a
  10-core M-series Mac). Run them with a generous timeout or in the
  background.

## Phase 1: the machine

1. Check the hardware and OS: `uname -m` must print `arm64` (Apple
   Silicon). Intel Macs are not supported.
2. Disk: about 6 GB free (game ~1 GB, `generated/` ~160 MB, each of
   `build/release`, `build/debug` and `SwARc/out` ~1.2 GB).
3. Xcode command line tools: `xcode-select -p` prints a path, or else run
   `xcode-select --install` (it opens a dialog, so ask the user to finish
   it).
4. Homebrew at `/opt/homebrew` (`brew --version`). If it is missing, ask
   the user to install it from https://brew.sh. Don't install it unasked.
5. Packages:

   ```sh
   brew install cmake ninja pkgconf llvm@22 sdl3 freetype fontconfig glslang spirv-cross
   brew install ffmpeg   # optional: only the ffmpeg CLI, for tools/ei_drive.sh screenshots
   ```

   The game does **not** link Homebrew's FFmpeg. It links the minimal
   build of the `ffmpeg/` submodule (Phase 3). `llvm@22` must be at
   `/opt/homebrew/opt/llvm@22`, because `CMakePresets.json` points
   `RECOMP_LLVM_ROOT` there. Check: `ls /opt/homebrew/opt/llvm@22/lib/libLLVMDemangle.a`.
6. Python venv for the tools and checks:

   ```sh
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```

## Phase 2: the repository and SwARc

1. Submodules: `SwARc` (the lifter and runtime, pinned upstream commit)
   and `ffmpeg` (FFmpeg tag `n9.1`):

   ```sh
   git submodule update --init          # after a plain clone
   git submodule status                 # both listed, no leading '-'
   ```

   (`git clone --recurse-submodules <url>` does both in one step.)
2. Apply this project's SwARc changes. First check whether they are
   already applied:

   ```sh
   git -C SwARc apply --reverse --check ../patches/swarc-local.patch && echo applied
   ```

   If not, apply them to the clean submodule:

   ```sh
   git -C SwARc apply ../patches/swarc-local.patch
   awk '/^diff --git/{f=$3; sub(/^a\//,"",f)} /^new file mode/{print f}' patches/swarc-local.patch \
     | xargs git -C SwARc add -N      # keep new files in `git -C SwARc diff`
   git -C SwARc diff | cmp - patches/swarc-local.patch && echo "SwARc == patch"
   ```

   If the patch does not apply, check `git -C SwARc status`. Local edits
   or a different commit than the superproject pins are the usual causes.
   Never discard changes in `SwARc/` without asking the user: they may be
   unsaved work that belongs in the patch.

## Phase 3: FFmpeg

```sh
tools/build_ffmpeg.sh
```

It configures the `ffmpeg/` submodule out of tree (`build/ffmpeg/obj`)
with only what the game needs (the Bink demuxer and decoders, MP3, IMA
ADPCM for a test, and libswscale; LGPL, no external libraries), and
installs it into `build/ffmpeg/install` in under a minute. Logs are in
`build/ffmpeg/{configure,make}.log`. Check:
`ls build/ffmpeg/install/lib/pkgconfig` lists `libavcodec.pc`,
`libavformat.pc`, `libavutil.pc` and `libswscale.pc`. The game's CMake
configure stops with a clear message when this is missing, and also if
pkg-config resolves FFmpeg anywhere else.

## Phase 4: the game files

1. Ask the user where their game is. The supported release is the
   **Polish retail Evil Islands: Klątwa Zagubionej Duszy, version 1.06**.
   They need the installed game folder, not the CD: the installer is a
   Windows program, so the folder comes from a Windows PC or VM where the
   game is installed (or from an installer run once under CrossOver/Wine
   only to unpack it. Wine never runs the game here).
2. Copy the whole installed folder into `original/` (ignored by git):

   ```sh
   mkdir -p original && cp -R "/path/to/Evil Islands/." original/
   ```

3. Verify the exact build. Addresses in this repository fit only this one:

   ```sh
   shasum -a 256 original/game.exe
   # must be 8ed3f9a500d84d822bd311b74b1b49d5cd16dd12d3502c27d7667957311036c1
   ```

   Any other hash: stop and tell the user. Other releases and languages
   are not supported, and nothing in the repository can adapt to them.
4. Check that the folder is complete:

   ```sh
   cd original && ls game.exe 2dintmmx.dll 3dfpfpu.dll mss32.dll binkw32.dll mp3dec.asi \
     res/texts.res res/textures.res res/speech.res maps movies stream camera config && cd ..
   ```

   Names may differ in case (`Res`, `Maps`). That is fine on the default
   case-insensitive APFS volume.
5. Optional HD textures: the fan-made HD Lands pack's `textures.res` and
   `objtextures.res` go into `original/hd/`; they are switched on later with
   `hd_textures = on` (see `docs/settings.md`). Only if the user asks.

## Phase 5: lift

1. Configure SwARc's standalone build (it provides `recomp_lift`):

   ```sh
   PKG_CONFIG_PATH="$PWD/build/ffmpeg/install/lib/pkgconfig" \
     cmake -S SwARc -B SwARc/out/build/debug -G Ninja -DCMAKE_BUILD_TYPE=Debug \
     -DRECOMP_LLVM_ROOT=/opt/homebrew/opt/llvm@22
   ```

   SwARc's own CMake looks FFmpeg up with pkg-config too, so it gets the
   Phase 3 build the same way. Only the lifter is built from this tree.
2. Lift (builds `recomp_lift`, empties `generated/` and lifts `game.exe`,
   `2dintmmx.dll`, and `3dfpfpu.dll` at 0x11000000, guided by
   `analysis/symbols/` and the manifests):

   ```sh
   tools/relift.sh
   ```

3. Check the result:

   ```sh
   head -3 generated/lift_report.txt     # functions 31936 / instructions 1088923 / files 92
   ls generated/gen_*.cpp | wc -l
   .venv/bin/python tools/check_unimplemented.py
   ```

   Different counts mean a different `game.exe`, symbols or lifter.
   Investigate before building. The ~98 unimplemented sites are known junk
   and data that `check_unimplemented.py` vets.

Re-lift whenever the lifter (`SwARc/tools/lifter_x86`), a manifest
(`game.manifest`, `lifter.manifest`, `tl.manifest`) or
`analysis/symbols/` changes. CMake picks up the regenerated files on the
next build.

## Phase 6: build

```sh
cmake --preset release && cmake --build --preset release   # build/release/evilislands
```

`release` (RelWithDebInfo) is the one to play and check with. `debug`
(`cmake --preset debug && cmake --build --preset debug`) is -O0 and much
slower in play. Build it only when debugging. The configure fails
on purpose if FFmpeg (Phase 3) or `generated/` (Phase 5) is missing.

Check: `build/release/evilislands --version` prints the version, and
`otool -L build/release/evilislands | grep libav` shows only
`build/ffmpeg/install` paths.

## Phase 7: verify

```sh
(cd build/release && ctest)            # SwARc and project unit/oracle tests (2 gfx tests skip)
tools/run_checks.sh --no-game          # instant checks: Unicorn, HLE coverage and ABI, settings, saves
tools/run_checks.sh                    # everything: also launches the game ~20 times (several minutes)
```

The game checks use a temporary data dir and never touch the user's saves.
Do not run two of them at once. `ctest`'s `pacing` test fails now and then
under load: rerun it alone before you call it a failure. Report every
failure with its output.

## Phase 8: run

```sh
cd build/release && ./evilislands ../../original
```

This opens the game in desktop fullscreen (Cmd+F toggles a window). It
plays the intro movies, then the main menu (NOWA GRA, WCZYTAJ GRĘ, ...).
Saves, settings (`evilislands.ini`), the log and crash reports are in
`~/Library/Application Support/evilislands/`. `evilislands --settings` shows
every setting. For a quick unattended smoke test instead of a human
playing:

```sh
D=$(mktemp -d); (cd build/release && XDG_DATA_HOME=$D EVILISLANDS_BACKGROUND=1 \
  EVILISLANDS_STARTUP_LOGOS=off exec ./evilislands ../../original) & P=$!
sleep 20; kill $P; ls "$D/evilislands/crashes" 2>/dev/null; tail -5 "$D/evilislands/evilislands.log"
```

No `crashes/` entries and a log without a fatal stop
(`$D/evilislands/evilislands.log`) mean it booted to the menu.

## Phase 9: the app (optional)

```sh
cmake --build --preset app    # build/release/Evil Islands.app (self-contained, ad-hoc signed)
cmake --build --preset dmg    # build/release/Evil Islands 0.1.dmg
.venv/bin/python tools/check_app_bundle.py
```

The app bundles its dylibs (SDL3, the minimal FFmpeg, ...) but no game
files: on first start it asks for the game folder and remembers it.
Remind the user that the app and dmg are for their own Macs only.

## After pulling new commits

```sh
git submodule update --init                 # if a pin moved (git submodule status shows '+')
```

- If the `SwARc` pin or `patches/swarc-local.patch` changed: SwARc needs
  the new patch on a clean checkout of the new pin. Save any local SwARc
  work into the patch first, or ask the user. Then reapply (Phase 2),
  re-lift and rebuild.
- If the `ffmpeg` pin or `tools/build_ffmpeg.sh` changed: run
  `tools/build_ffmpeg.sh`, then reconfigure (`cmake --preset release`).
- If the lifter, a manifest or `analysis/symbols/` changed: `tools/relift.sh`.
- Then `cmake --build --preset release` and Phase 7.

## When something fails

| Symptom | Cause and fix |
|---|---|
| `No FFmpeg in .../build/ffmpeg/install` at configure | Run Phase 3 (`git submodule update --init ffmpeg` first if `ffmpeg/` is empty). |
| `libavcodec resolved to '...', not the FFmpeg in ...` | Stale cache from an older build: delete `build/<preset>/CMakeCache.txt` and configure again. |
| `Could NOT find SDL3` / LLVM demangle errors | A Homebrew package is missing, or `llvm@22` is not at `/opt/homebrew/opt/llvm@22` (Phase 1). |
| `git apply` of the SwARc patch fails | SwARc is not at the pinned commit or has local edits (Phase 2). Do not force it. |
| SHA-256 of `game.exe` differs | Unsupported release. Stop and tell the user. |
| `version patch failed` at start (exit 3) | `res/texts.res` is not the 1.06 Polish one: the folder is a different release or damaged. |
| A fatal stop naming an unlifted VA or an unimplemented API | A real gap in the lift or the HLE: report it with the crash report (`crashes/`). Fixing it is development work (see `AGENTS.md`), never a stub. |
| The game window never shows, log ends early | Read `evilislands.log` in the data dir and the newest file in `crashes/`. |
| Game checks fail together on screenshots | Another game instance was running: kill it and rerun the check alone. |
