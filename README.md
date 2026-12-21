<p align="center">
  <img src="resources/icon.png" width="200" alt="EI Recomp icon: a golden dragon with red scales">
</p>

<h1 align="center">EI Recomp</h1>

> [!IMPORTANT]
> **Unofficial fan project.** EI Recomp is an independent, non-commercial
> recompilation of Evil Islands. It is not affiliated with, endorsed by or
> supported by Nival Interactive, 1C, Fishtank Interactive, Lemon
> Interactive or any other rights holder. It contains no game files: you
> need your own copy of the game.

A native Apple Silicon (arm64 macOS) recompilation of **Evil Islands**
(2000). The game's 32-bit Windows code is translated to C++ and compiled
for the Mac: no Wine, no Rosetta, no emulator. Windows, DirectX 7, sound and
video are reimplemented on SDL3, Metal, CoreText and FFmpeg.

**Version 0.1**: early, but playable through the tutorial island, the first
village and further into Gipath.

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

**Evil Islands: Curse of the Lost Soul** (Polish *Klątwa Zagubionej Duszy*,
Russian *Проклятые земли*) is a 3D role-playing game with a strong stealth
side by **Nival Interactive**, set in the world of Allods. You play Zak, who
wakes on the island of Gipath with no memory and fights, sneaks and talks
his way across three islands to find out who he is.

## Getting started

You build the game yourself, on your own Mac, from your own copy of the
**Polish retail release, version 1.06**; other releases do not work yet.
**[INSTALLATION.md](INSTALLATION.md)** walks you through it step by step:
the tools, which game files are needed, building, playing and updating.

A build contains no game assets, but it does contain the game's program
code, translated from your copy. That code belongs to the game's rights
holders: keep your build to your own Macs and don't share it.

## What works

- Start-up, intro and story videos, main menu, options, new game, saving
  and loading.
- The tutorial island and the first village: walking, combat, looting,
  spells, dialogue with voice; later saves in Gipath load and play.
- Any resolution the game offers (4:3 and widescreen), sharp on Retina, full
  screen or windowed (Cmd+F), frames timed to the display (60 and 120 Hz).
- Music, sound effects and speech; key remapping; the game's graphics
  options, including soft shadows, 32-bit colour and antialiasing.
- Additions: optional HD textures (the fan-made HD Lands pack), a skill
  reset on the skills screen, a Mac app with its own icon, and crash
  reports that explain themselves.

Not yet: the rest of the campaign is untested, some screens (inventory,
trade, character) need checking, the credits show no text, and multiplayer
is not supported. Details: [docs/status.md](docs/status.md).

## How it works

[SwARc](https://github.com/JTM-rootstorm/SwARc) (MIT) translates
`game.exe` and its two graphics libraries from x86 to C++ function by
function, with exact integer and x87 floating-point behaviour, and provides
the Windows, DirectX, Miles and Bink replacements; this project adds the
game-specific parts and its changes to SwARc (`patches/swarc-local.patch`).
For developers and coding agents: [AGENTS.md](AGENTS.md) (code structure and
workflows), [docs/settings.md](docs/settings.md),
[docs/app_bundle.md](docs/app_bundle.md),
[docs/crash_reports.md](docs/crash_reports.md),
[docs/save_format.md](docs/save_format.md).

## Legal

Evil Islands: Curse of the Lost Soul © 2000 Nival Interactive. It was
published by 1C in Russia, by Fishtank Interactive in North America and by
Lemon Interactive in Poland. Evil Islands, Allods, Nival and all related
names, artwork, music and other assets belong to their respective owners.
This is an independent, non-commercial compatibility project; it is not
affiliated with or endorsed by Nival Interactive, 1C or any of the game's
publishers. It distributes no game files, code or assets: you need your own
copy of the game, and builds made from it are not to be shared (see
[Getting started](#getting-started)). The screenshots in `docs/screenshots/` show the game's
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
