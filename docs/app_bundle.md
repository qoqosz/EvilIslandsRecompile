# Version and the Mac app bundle

## Version

The project version is `project(EvilIslands VERSION ...)` in `CMakeLists.txt`
(the one place). CMake turns it into `ei_version.h` (`EI_VERSION`, build dir
only). It is shown by `evilislands --version`, in the startup log line
(`starting Evil Islands 0.2 from ...`), in the app's `Info.plist`
(`CFBundleShortVersionString`, `CFBundleVersion`) and in the main menu.

The menu's "Wersja 1.06" is the entry `string version_name` of the game's
archive `res/texts.res`. `src/version_patch.cpp` verifies its text, adds the
line "Recomp: 0.2" below it (the longer text goes to the end of the file and
the entry points there), writes the patched copy to the install overlay
(`<data dir>/install/res/texts.res`, which the runtime reads before the game
folder; the user's `original/` is never touched), and stops the start with an
error if the bytes are not as expected. `tools/check_version.py` checks the result.

## App bundle

```sh
cmake --preset release
cmake --build --preset app
open "build/release/Evil Islands.app"
tools/check_app_bundle.py "build/release/Evil Islands.app"   # also part of tools/run_checks.sh
```

`cmake/make_app_bundle.py` copies the executable to `Contents/MacOS`, every
non-system dylib it needs (SwARc's `librecomp_*`, SDL3, FFmpeg and their
dependencies) to `Contents/Frameworks` with `@rpath` install names, writes
`Info.plist`, makes the icon (`cmake/extract_icon.py`, to
`Resources/evilislands.icns`) and ad-hoc signs the result. Game data is
never copied into the bundle.

### Icon

The icon is `resources/icon.png` (1024x1024, a cut-out dragon on
transparency), used as it is. For artwork that is a tile on white instead,
`tools/make_icon.py <artwork> <out.png>` cuts the tile out and puts it on
macOS's icon grid.

Without `resources/icon.png` the icon comes from the user's own `game.exe`;
`-DEI_ICON=<png or exe>` picks another. With neither the bundle gets no icon
and a warning.

### Disk image

```sh
cmake --build --preset dmg   # build/release/Evil Islands <version>.dmg
```

`cmake/make_dmg.py` puts the app and a link to `/Applications` into a
compressed image, verifies it, mounts it read-only and checks the app's
signature there. Like the app, the image holds code lifted from your copy
of the game: it is for installing on your own Macs, not for sharing. The
app is ad-hoc signed, not notarized: copied to another Mac, it opens the
first time with Control-click > Open (or System Settings > Privacy &
Security > Open Anyway).

### Finding the game folder

In order: the command-line argument; the `game_dir` setting
(`EVILISLANDS_GAME_DIR` or `game_dir` in the settings file, docs/settings.md); the folder
remembered in `<data dir>/game_dir.txt`; a folder named `Evil Islands` or
`original` next to the `.app` (or the executable); the source tree's
`original/` for a plain build; otherwise a native folder picker (the chosen
folder must contain `game.exe` and is remembered). If nothing valid is found
a message box says what is needed and the app exits.

The data dir is `$XDG_DATA_HOME/evilislands` or
`~/Library/Application Support/evilislands`. Launched from Finder (no
terminal) the log goes to `<data dir>/evilislands.log` (the previous one kept
as `.log.old`); nothing depends on the working directory.
