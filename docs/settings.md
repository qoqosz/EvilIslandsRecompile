# Settings

Everything the game can be told from outside (resolution, fullscreen,
frame cap, test hooks, debug output) is a *setting* with a name such as
`MAX_FPS`. A setting comes from, in this order:

1. the environment variable `EVILISLANDS_<NAME>` (e.g.
   `EVILISLANDS_MAX_FPS=30`), when it is set, even to an empty value;
2. the settings file;
3. otherwise the built-in default.

## The settings file

`~/Library/Application Support/evilislands/evilislands.ini` (the data dir:
`$XDG_DATA_HOME/evilislands/` when XDG_DATA_HOME is set), next to the saves
and the game's own settings. The first start writes it with every setting
commented out, each with what it does and the values it takes; it is
never overwritten after that. To set one, remove the `;` in front of its
name and give it a value:

```ini
[display]
max_fps = 30
fullscreen = window
resolution = 1280x800
```

- `;` or `#` starts a comment line.
- `[section]` lines group the keys for the reader; a key means the same in
  any section.
- Keys are setting names in any case; the value is the rest of the line,
  trimmed, with surrounding quotes removed. A later line for the same key
  wins.
- A key that is not a setting, or a line that is not `key = value`, is
  reported in the log (`warning: settings: <file>:<line>: ...`) and
  ignored.

`EVILISLANDS_SETTINGS_FILE=<file>` (environment only) reads another file
instead; `EVILISLANDS_SETTINGS_FILE=none` reads none (scripted checks run
in a fresh data dir, so a user's file never reaches them).

`evilislands --settings` lists every setting with the value in effect and
where it comes from (environment, file or default), then exits.

## The settings

The file itself is the full reference. Sections:

- **game**: `game_dir` (the original game's folder), `startup_logos` (`off`
  leaves out the two company logos at startup; the game's other movies always
  play, and Esc skips the one playing).
- **display**: `resolution`, `hd_textures` (see below), `fullscreen`
  (window, desktop, exclusive), `window_scale`, `max_fps`, `pacing` (display or timer, see below),
  `vsync`, `host_cursor`, `gfx`.
- **performance**: `tl_native`, `x87_runs`, `x87_double` (switches to
  compare the fast paths with the exact code; leave them unset).
- **debug**: traces, reports and dumps (`trace`, `fps_report`, `hitch`,
  `tl_check`, ...).
- **test**: hooks for automated runs (`background`, `test_input`,
  `shot_dir`, ...).

## HD textures

Off by default, the game can use the fan-made
[HD Lands](https://hd-lands.gipat.ru/) 1.4.0 texture pack. Nothing of it ships with this project: download it and copy
two of its files into a folder named `hd` in the game folder, next to
`res`:

```
original/
  res/            the game's own files, never changed
  hd/
    textures.res      the landscape
    objtextures.res   trees, objects, minimaps, combat icons
```

`hd_textures` then chooses, at the next start:

- `off` (the default): the game's own textures;
- `terrain`: only the landscape, with the game's own objects and UI;
- `on`: both files. This is more than a sharper original: trees, icons,
  the world map and the minimaps are redrawn.

Without the files the game uses its own textures. The pack's other files
(`texts.res`, `outro.res`, `config.reg`) are not used, as they would replace
texts with Russian ones, nor is its `escmenu00labels.mmp`: the Esc menu's
labels are a picture, Russian in the pack.

The first start with the pack merges it with the game's `textures.res`
into `hd/textures.res` (about 820 MB) in the data dir, and links it as
`install/res/textures.res`, which the game reads instead of its own. It is
made again only when the pack, the game's file or the choice between `on`
and `terrain` changes; with `off` it stays, unused, and can be deleted.
A damaged pack or a full disk stops the start with a message. Code: `src/hd_textures.cpp`; check: `tools/check_hd_textures.py`.

## Frame pacing

The game is capped at 60 frames per second. Presents follow the display's
own refreshes (`pacing = display`, the default on macOS): a frame lasts a
whole number of refreshes (one on a 60 Hz display, two on a 120 Hz
ProMotion display) and is presented half a refresh before a vsync, so
every frame is shown for the same time. With `pacing = timer` (the old
behaviour) presents follow a 60 Hz timer that drifts against the display;
whenever the two come into phase, frames are shown for one and three
refreshes in turn (judder). Measured on a 120 Hz built-in display, two
minutes each in the main menu: timer 110 of 7,214 frames off the
two-refresh cadence (in bursts), display 2 of 7,213. When the cap and the
refresh rate do not fit within 1% (60 fps on 75 or 144 Hz, 25 fps on
120 Hz), pacing falls back to the timer. `fps_report = 5` prints the
cadence every 5 seconds.
