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

- **game**: `game_dir` (the original game's folder).
- **display**: `resolution`, `fullscreen` (window, desktop, exclusive),
  `window_scale`, `max_fps`, `pacing` (display or timer, see below),
  `vsync`, `host_cursor`, `gfx`.
- **performance**: `tl_native`, `x87_runs`, `x87_double` (switches to
  compare the fast paths with the exact code; leave them unset).
- **debug**: traces, reports and dumps (`trace`, `fps_report`, `hitch`,
  `tl_check`, ...).
- **test**: hooks for automated runs (`background`, `test_input`,
  `shot_dir`, ...).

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
