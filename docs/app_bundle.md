# Version and the Mac app bundle

## Version

The project version is `project(EvilIslands VERSION ...)` in `CMakeLists.txt`
(the one place). CMake turns it into `ei_version.h` (`EI_VERSION`, build dir
only). It is shown by `evilislands --version`, in the startup log line
(`starting Evil Islands 0.0.1 from ...`), in the app's `Info.plist`
(`CFBundleShortVersionString`, `CFBundleVersion`) and in the main menu.

The menu's "Wersja 1.06" is a string in the game's `res/texts.res` (a 16-byte
NUL-padded slot at file offset 0x88D90). `src/version_patch.cpp` verifies
that exactly one such string exists, writes a patched copy to the install
overlay (`<data dir>/install/res/texts.res`, which the runtime reads before
the game folder; the user's `original/` is never touched), and stops the
start with an error if the bytes are not as expected or the text does not
fit. `tools/check_version.py` checks the result.

## App bundle

```sh
cmake -S . -B build-app -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo \
      -DRECOMP_LLVM_ROOT=/opt/homebrew/opt/llvm@22
cmake --build build-app --target app
open "build-app/Evil Islands.app"
tools/check_app_bundle.py build-app/"Evil Islands.app"   # or EI_BUILD_DIR=build-app tools/run_checks.sh
```

`cmake/make_app_bundle.py` copies the executable to `Contents/MacOS`, every
non-system dylib it needs (SwARc's `librecomp_*`, SDL3, FFmpeg and their
dependencies) to `Contents/Frameworks` with `@rpath` install names, writes
`Info.plist`, extracts the icon from the game's own `game.exe`
(`cmake/extract_icon.py`, to `Resources/evilislands.icns`; without it the
bundle gets no icon and a warning) and ad-hoc signs the result. Game data is
never copied into the bundle.

### Finding the game folder

In order: the command-line argument; `EVILISLANDS_GAME_DIR`; the folder
remembered in `<data dir>/game_dir.txt`; a folder named `Evil Islands` or
`original` next to the `.app` (or the executable); the source tree's
`original/` for a plain build; otherwise a native folder picker (the chosen
folder must contain `game.exe` and is remembered). If nothing valid is found
a message box says what is needed and the app exits.

The data dir is `$XDG_DATA_HOME/evilislands` or
`~/Library/Application Support/evilislands`. Launched from Finder (no
terminal) the log goes to `<data dir>/evilislands.log` (the previous one kept
as `.log.old`); nothing depends on the working directory.
