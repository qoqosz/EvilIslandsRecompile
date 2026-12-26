# Installing EI Recomp

EI Recomp is an **unofficial** fan project. You build it on your own Mac,
from your own copy of Evil Islands: the project ships no game files and no
ready-made app. This guide takes you from a fresh Mac to the game running in
about 30 to 45 minutes, most of it waiting for the computer.

> [!WARNING]
> **Tested only with the Polish retail release of the game, version 1.06**
> (*Evil Islands: Klątwa Zagubionej Duszy*; its main menu says
> "Wersja 1.06"). Other versions and other languages have not been tested
> and are not expected to work: the recompilation is made for the exact
> program file of this release, and Step 3 checks that you have it.

Each step says **what it is for**, **what to do** and **how to tell it
worked**. Commands go into the Terminal app; copy them one block at a time.

## Before you start

You need:

- **A Mac with Apple Silicon** (M1 or later). Intel Macs are not supported.
- **About 6 GB of free disk space**: ~1 GB for the game files, the rest for
  the tools and the build.
- **An internet connection**, to download the build tools and the source
  code.
- **Your own copy of the game:** the Polish retail *Evil Islands: Klątwa
  Zagubionej Duszy*, version 1.06 (published by Lemon Interactive), the only
  release tested so far (see the warning above).

## What goes where

| What | Where |
|---|---|
| Build tools (compilers, libraries) | Homebrew, in `/opt/homebrew` |
| The source code, your copy of the game files, the build | The folder you download the project into (Step 2), e.g. `~/EvilIslandsRecompile` |
| The game program | `build/release/evilislands` in that folder, and optionally `Evil Islands.app`, which you can drag into `/Applications` |
| Your saves, settings, log and crash reports | `~/Library/Application Support/evilislands/` |

Your game files are only ever read, never changed. Saves and settings the
game writes go to the folder in your Library, not into the game folder.

## Step 1: Install the developer tools

**What for:** compiling the game needs Apple's command line tools, a
package manager (Homebrew) and a handful of libraries: SDL3 (window, input,
sound, graphics on Metal), LLVM, FreeType and the shader tools.

1. Install Apple's command line tools. A dialog opens; follow it:

   ```sh
   xcode-select --install
   ```

   If it says they are already installed, that's fine.
2. Install Homebrew by following the instructions on
   [brew.sh](https://brew.sh) (skip this if `brew --version` already works).
3. Install the packages:

   ```sh
   brew install cmake ninja pkgconf llvm@22 sdl3 freetype fontconfig glslang spirv-cross
   ```

**Check:** `brew --version` and `cmake --version` both print a version, and
`ls /opt/homebrew/opt/llvm@22` lists a folder.

## Step 2: Download the source code

**What for:** this gets the project and its two building blocks, which come
in as git submodules pinned to exact versions:

- **SwARc**, the open-source tool that translates the game's Windows x86
  code into C++ and provides the replacements for Windows, DirectX, sound
  and video;
- **FFmpeg**, used to play the game's music, speech and videos.

```sh
cd ~
git clone --recurse-submodules https://github.com/qoqosz/EvilIslandsRecompile.git
cd EvilIslandsRecompile
```

Stay in this folder for all the following steps.

**Check:** `git submodule status` lists `SwARc` and `ffmpeg`, neither line
starting with `-`.

## Step 3: Copy your game files

**What for:** the recompilation is made from your copy of the game. Its
program files are translated in Step 6, and the game reads its maps,
textures, sounds, music and videos from this folder every time it runs.

1. **Get the installed game folder.** The game's installer is a Windows
   program, so you need the folder the game is installed into, not the CD
   itself. Copy it from a Windows PC (or a Windows virtual machine) where the
   game is installed; by default it is
   `C:\Program Files (x86)\Evil Islands`. If the game was installed without
   some folders (for example the videos left on the CD), copy those from the
   CD into the same folder: everything must be in this one place.
2. **Put it into the project**, in a folder named `original` (the project
   never uploads or shares it):

   ```sh
   mkdir -p original
   cp -R "/path/to/Evil Islands/." original/
   ```

   Replace `/path/to/Evil Islands` with where your copy is, for example a
   USB stick under `/Volumes/...`.
3. **Check the release.** This prints a fingerprint of the game's program:

   ```sh
   shasum -a 256 original/game.exe
   ```

   It must start with `8ed3f9a500d84d82` (in full:
   `8ed3f9a500d84d822bd311b74b1b49d5cd16dd12d3502c27d7667957311036c1`).
   If it is different, you have a release that has not been tested (another
   version or language). Stop here: the next steps would most likely not
   produce a working game.

**What the game folder contains, and what each part is for:**

| File or folder | What it is | Used by EI Recomp |
|---|---|---|
| `game.exe` | The game's program | Yes: translated to native code in Step 6; also read at start |
| `2dintmmx.dll` | The game's 2D drawing library | Yes: translated in Step 6 |
| `3dfpfpu.dll` | The game's 3D transform and lighting library | Yes: translated in Step 6 |
| `res/` | Data archives: texts, textures, models, sounds, speech, menus | Yes |
| `maps/` | The islands and their zones | Yes |
| `movies/` | Intro and story videos (Bink) | Yes |
| `stream/` | Music (MP3) | Yes |
| `camera/`, `config/`, `textures/` | Camera paths, default settings and key bindings, more textures | Yes |
| `mss32.dll`, `binkw32.dll`, `mp3dec.asi` | The original's sound and video libraries for Windows | Replaced by EI Recomp's own code; keep them, they do no harm |
| `starter.exe`, `autorun.*`, `mp/`, others | Windows launcher, CD autorun, multiplayer | Not used; keep them anyway |

The simplest rule: copy the whole folder and don't remove anything.

**Check:** this lists each name without an error:

```sh
ls -d original/game.exe original/2dintmmx.dll original/3dfpfpu.dll original/res original/maps original/movies original/stream
```

## Step 4: Prepare SwARc

**What for:** this project needs a few changes to SwARc that are not part of
the published version yet (old DirectInput, sound formats, graphics fixes
and more). They are kept as one patch file and applied here.

```sh
git -C SwARc apply ../patches/swarc-local.patch
```

**Check:** the command prints nothing. Running it a second time is not
needed; if you do, it complains that the changes are already there.

## Step 5: Build FFmpeg

**What for:** the game's videos (Bink), music and speech (MP3) are decoded
with FFmpeg. This builds a small version of it with only those parts, under
the LGPL licence. It goes into `build/ffmpeg/install` inside the project and
nowhere else on your Mac. Takes about a minute.

```sh
tools/build_ffmpeg.sh
```

**Check:** the last line says `FFmpeg 9.1 installed in ...`.

## Step 6: Translate the game's code

**What for:** this is the heart of the project. SwARc reads `game.exe` and
its two libraries from `original/` and writes their code out as C++ (about
90 files in `generated/`), which Step 7 compiles for your Mac. The output is
made from your copy only and stays on your Mac. Takes a few minutes.

```sh
PKG_CONFIG_PATH="$PWD/build/ffmpeg/install/lib/pkgconfig" \
  cmake -S SwARc -B SwARc/out/build/debug -G Ninja -DCMAKE_BUILD_TYPE=Debug \
  -DRECOMP_LLVM_ROOT=/opt/homebrew/opt/llvm@22
tools/relift.sh
```

**Check:** `head -3 generated/lift_report.txt` shows
`functions 31936`, `instructions 1088923` and `files 92`. Other numbers
mean the game files differ from the supported release.

## Step 7: Build the game

**What for:** compiles the translated game code together with the
replacements for Windows, DirectX, sound and video into one native program.
The first build is the longest step: 5 to 15 minutes, depending on your Mac.

```sh
cmake --preset release
cmake --build --preset release
```

**Check:** `build/release/evilislands --version` prints the version, e.g.
`evilislands 0.2`.

## Step 8: Play

**What for:** starting the game. Pick one of the two ways.

**A. Straight from the build folder** (quickest):

```sh
cd build/release && ./evilislands ../../original
```

**B. As a Mac app** you can keep in `/Applications` and start from the Dock
or Launchpad:

```sh
cmake --build --preset app
```

This makes `build/release/Evil Islands.app`. Drag it into `/Applications`
in Finder (or run `cmake --build --preset dmg` for a disk image with the app
and an Applications shortcut). The app contains no game files. On its first
start it asks for the game folder: choose the `original` folder from
Step 3, or wherever you keep your game files. It remembers the choice.

**Check:** the game starts full screen, plays the two company logos (Esc
skips them) and shows the main menu with **Wersja 1.06** and
**Recomp: 0.2** in the bottom right corner. Cmd+F switches between full
screen and a window. A new game begins with the intro video.

## Optional: Check the build

**What for:** the project's automated checks confirm the build works the
way it should: they translate sample code and compare it with a reference
CPU emulator, check every replaced Windows function, and start the game
about twenty times with scripted mouse and keyboard input to check menus,
movement, combat, saving, sound and graphics. They use a temporary folder,
never your own saves. Takes several minutes; don't use the Mac for other
games meanwhile.

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
(cd build/release && ctest)
tools/run_checks.sh
```

**Check:** `ctest` ends with `100% tests passed` and `run_checks.sh` with
`exit 0` and no `FAILED` line.

## Optional: HD textures

**What for:** sharper landscape, object and interface textures from the
fan-made HD Lands pack. Off by default.

1. Download the pack from [hd-lands.gipat.ru](https://hd-lands.gipat.ru/).
2. Copy its `textures.res` and `objtextures.res` into a folder named `hd`
   inside your game folder (`original/hd/`).
3. Open `~/Library/Application Support/evilislands/evilislands.ini` and set
   `hd_textures = on` (or `terrain` for only the landscape).

The game folder is still not changed: the merged textures are kept in
`~/Library/Application Support/evilislands/hd/`.

## Settings

The first start writes
`~/Library/Application Support/evilislands/evilislands.ini`, with every
setting listed, commented out and explained: resolution (e.g.
`resolution = 1280x800`), full screen or window, frame cap, the publisher
logos at start, HD textures. The game's own options menu works as well.
`build/release/evilislands --settings` shows what is in effect. Every
setting, its default, its possible values and what it changes:
[Appendix: the settings file](#appendix-the-settings-file).

## What is kept in your Library

`~/Library/Application Support/evilislands/` holds:

- `install/saves/`: your saved games;
- `evilislands.ini`: your settings; `registry.txt`: the game's own options;
  `install/config/keyboard.ini`: your key bindings;
- `evilislands.log`: the log of the last start;
- `crashes/`: a report for each crash, useful when reporting a problem;
- `hd/`: the merged HD textures, if you use them.

## Updating to a newer version

**What for:** getting fixes and improvements. In the project folder, run
these in order. The first line takes the old SwARc changes back out, so the
new ones can go in cleanly:

```sh
git -C SwARc apply -R ../patches/swarc-local.patch
git pull
git submodule update --init
git -C SwARc apply ../patches/swarc-local.patch
tools/build_ffmpeg.sh
tools/relift.sh
cmake --build --preset release
```

That is Steps 4 to 7 again, and is always safe to repeat. If you use the
app, build it again too (`cmake --build --preset app`) and replace the copy
in `/Applications`. Your saves and settings are kept.

## Uninstalling

1. Delete `Evil Islands.app` from `/Applications`, if you installed it.
2. Delete the project folder (this also removes the copy of the game files
   in `original/`).
3. To remove your saves and settings too, delete
   `~/Library/Application Support/evilislands/`.
4. Optionally remove the Homebrew packages from Step 1 with
   `brew uninstall ...`, if nothing else uses them.

## When something goes wrong

| What you see | What to do |
|---|---|
| The fingerprint in Step 3 does not match | Your copy is a release that has not been tested. Only the Polish retail 1.06 has been. |
| `git apply` in Step 4 fails | If `git -C SwARc apply --reverse --check ../patches/swarc-local.patch` prints nothing, the changes are already in and you can go on. Otherwise SwARc is not in its clean state: run `git submodule update --init` again; if you changed files inside `SwARc/` yourself, save them first. |
| `No FFmpeg in .../build/ffmpeg/install` | Step 5 was skipped or failed: run it again. |
| `Could NOT find SDL3` or LLVM errors | A package from Step 1 is missing: run the `brew install` line again. |
| `version patch failed` when starting | The game's text file `res/texts.res` is not the one from the supported release. |
| The game stops with a message about an unknown function or address | A part of the game the project does not cover yet. Report it with the newest file from `~/Library/Application Support/evilislands/crashes/`. |
| An app copied to another of your Macs won't open | It is not notarized: Control-click it and choose Open, or allow it in System Settings > Privacy & Security. |

## Please keep your build to yourself

The built game, the app and the disk image contain the game's program code,
translated from your copy. That code belongs to the game's rights holders,
so use your build on your own Macs only and don't share it. Anyone else
builds their own from their own copy, with this guide.

## Appendix: the settings file

**Where:** `~/Library/Application Support/evilislands/evilislands.ini`. The
first start writes it with every setting listed, explained and commented
out, so out of the box everything has its default.

**How to change a setting:** quit the game, open the file in any text
editor (TextEdit works), remove the `;` in front of the setting's name and
give it a value, for example:

```ini
[display]
resolution = 1280x800
max_fps = 120
```

Save the file and start the game. Lines starting with `;` are comments; the
`[section]` headings only group the settings. To go back to a default, put
the `;` back or delete the line.

**Other ways to set them:** an environment variable `EVILISLANDS_<NAME>`
overrides the file for one start, e.g.
`EVILISLANDS_RESOLUTION=1920x1080 ./evilislands ../../original`.
`./evilislands --settings` lists every setting with the value in effect and
where it came from (default, file or environment).

The game's own options (sound volume, the graphics options such as
shadows, texture quality, 32-bit colour or antialiasing, key bindings) are
not in this file: change them in the game's Options menu. They are kept in
the same folder: `registry.txt` for the options, `install/config/keyboard.ini`
for the key bindings.

### [game]

| Setting | Default | Possible values | What it changes |
|---|---|---|---|
| `game_dir` | not set: the folder chosen last time, an `Evil Islands` or `original` folder next to the app, else the app asks | a folder | Where your game files are (the folder with `game.exe`). Set it to move to another copy without being asked. |
| `startup_logos` | `on` | `on`, `off` | The two company logo videos at start. `off` goes straight to the main menu. Other videos always play; Esc skips the one playing. |
| `settings_file` | this file | a file, or `none` | Environment only (`EVILISLANDS_SETTINGS_FILE`): read another settings file instead, or none at all. Has no effect inside the file. |

### [display]

| Setting | Default | Possible values | What it changes |
|---|---|---|---|
| `resolution` | the game's saved choice (800x600 at first) | `WxH`, from `640x480` to `7680x4320`, e.g. `1280x800`, `1920x1080` | The game's resolution, the same as choosing it in the game's options (and saved like it). Widescreen sizes show a wider view; nothing is stretched, and the loading screens keep 4:3 with black sides. |
| `fullscreen` | `desktop` | `window`, `desktop`, `exclusive` | `desktop`: full screen over the desktop, the picture scaled to fit with its shape kept. `window`: a window. `exclusive`: switches the display itself to the game's mode. Cmd+F (or Alt+Enter) switches while playing. |
| `window_scale` | `1` | `0` to `16` | Window size in points per game pixel: at `1`, an 800x600 game is an 800x600-point window (sharp and twice as many pixels on Retina); `0` is pixel for pixel (small on Retina). The window never grows past the screen. |
| `max_fps` | `60` | a frame rate; `0`: no cap | The most frames per second the game shows. Higher than 60 helps on 120 Hz displays; lower saves battery. |
| `pacing` | `display` | `display`, `timer` | Where the frame rhythm comes from. `display` keeps every frame on screen for the same number of display refreshes (smooth); `timer` uses its own clock, which drifts against the display (judder). |
| `vsync` | `0` | `0`, `1` | `1`: every frame waits for the display (classic vsync; can stall while the window is hidden). Frames are timed to the display anyway (see `pacing`). |
| `host_cursor` | `1` | `0`, `1` | `1`: the mouse pointer is the Mac's own, drawn from the game's cursor images, so it moves smoothly and keeps moving while a level loads. `0`: the game draws the pointer itself, as the original. |
| `hd_textures` | `off` | `on`, `terrain`, `off` | The HD Lands texture pack, from the `hd` folder in your game folder (see [Optional: HD textures](#optional-hd-textures)). `on`: landscape, objects and interface; `terrain`: the landscape only; `off`: the game's own textures. |
| `gfx` | `gpu` | `gpu`, `d3d9` | The graphics backend: `gpu` is Metal on a Mac. `d3d9` exists only in Linux builds; leave this alone. |

### [performance]

All four are on by default. Turning one off makes the game slower; they are
there to compare with the original behaviour when looking into a problem.

| Setting | Default | Possible values | What it changes |
|---|---|---|---|
| `shadow_cache` | `1` | `0`, `1` | `1`: shadows of objects that don't move are redrawn only when they would look different (measured at the village gate with soft shadows: 29 to 60 fps). `0`: redrawn every time, as the original does. |
| `tl_native` | `1` | `0`, `1` | `1`: the 3D transform and lighting, and some matrix and visibility maths, run as hand-written native code giving exactly the same results. `0`: the translated original code. |
| `x87_runs` | `1` | `0`, `1` | `1`: fast paths for stretches of the original's floating-point code. `0`: the exact model only. |
| `x87_double` | `1` | `0`, `1` | `1`: a faster path for floating-point code whose results it gives exactly. `0`: off. |

### [debug]

For finding problems and reporting them. None of these is needed to play.

| Setting | Default | Possible values | What it changes |
|---|---|---|---|
| `shot_every` | off | a number of frames | Saves every Nth frame as `frame_NNNNN.bmp` (and images drawn straight to the screen, such as loading screens and videos, as `front_NNNNN.bmp`). |
| `shot_from` | the first frame | a frame number | With `shot_every`: the first frame saved. |
| `shot_dir` | the current folder | a folder | Where those screenshots go. |
| `fps_report` | off | seconds | Every so many seconds, writes the frame rate and how evenly frames were shown to the log. |
| `hitch` | off | milliseconds | Writes to the log every frame that took longer than this. |
| `trace` | `0` | `0`, `1` | `1`: logs every call the game makes to Windows (very slow, very long log). |
| `trace_filter` | all calls | text | With `trace`: only calls whose `dll!name` contains this text. |
| `watchdog_secs` | `5` | seconds; `0`: off | Reports a game thread stuck in one place for this long. |
| `pump_log` | `0` | `0`, `1` | Reports stretches in which window events were not handled (the window feels frozen). |
| `host_cursor_log` | `0` | `0`, `1` | Reports when the Mac's pointer stands in for the game's. |
| `host_cursor_dump` | off | a folder | Saves each new pointer image there as a BMP. |
| `audio_dump` | off | a file | Appends everything the game plays to this file (raw samples). |
| `check_indices` | `0` | `0`, `1` | Reports 3D draws that refer past the end of their data. |
| `tl_check` | `0` | `0`, `1` | Runs both the native maths (see `tl_native`) and the original code it replaces, and reports any difference. Slow. |
| `crash_test` | off | `dll!name[:n]` | Makes that Windows function fail on its nth call (default the first), to test crash reports. |

### [test]

Used by the project's automated checks. Leave them unset when playing.

| Setting | Default | Possible values | What it changes |
|---|---|---|---|
| `background` | `0` | `0`, `1` | Automated runs: the game stays a window behind others, ignores the real mouse and keyboard, and shows no message boxes that wait for a click. |
| `desktop` | the real desktop size | `WxH` | The desktop size the game is told about. |
| `test_input` | off | a file | Scripted mouse and keyboard input: lines of `<seconds> <command>` (`pointer`, `click`, `doubleclick`, `move`, `wheel`, `key`, `text`, `shot`). |
| `test_input_follow` | `0` | `0`, `1` | `1`: keeps reading `test_input` as it grows, for driving the game step by step. |
| `test_focus` | off | `lost,regained` (seconds) | Makes the window lose focus and get it back at those times. |
| `test_stall` | off | `at,length` (seconds) | Stalls the game at that time, for that long. |
| `original_version` | `0` | `0`, `1` | `1`: the main menu shows only the original "Wersja 1.06", without this build's version. |
