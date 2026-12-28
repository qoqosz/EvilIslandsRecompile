# Status

## Done
- HLE ABI audit (tools/check_hle_abi.py, in run_checks.sh, no game launch): the
  built runtime dumps its handler table (`evilislands --dump-hle`: dll, name,
  stdcall pops or cdecl) and it is compared with tools/data/win32_abi.tsv
  (mingw-w64 lib32 .def files, mingw-w64 COM headers, decorated PE exports of
  mss32/binkw32 and the `ret N` of its undecorated ones) plus
  tools/data/win32_abi_extra.tsv (hand-checked gaps, each row cites its
  evidence). Fails on any disagreement for an imported function or COM method.
  Regenerate the data with tools/gen_win32_abi.py (see its docstring);
  tools/audit_callsites.py gives independent call-site evidence (caller
  `add esp, N` after the call) from the game binaries. Found and fixed 5:
  PolyDraw, GetClassLongA, ModifyMenuA, ScrollWindowEx and dsound ordinal #2
  (DirectSoundEnumerateA, was a DirectSoundCreate with 3 args). SwARc test:
  hle_abi_win32.
- Project version 1.0 (was 0.2) (CMakeLists.txt), shown in the main menu as
  "Recomp: 1.0" under the original "Wersja 1.06", `--version` and the log; self-contained `Evil Islands.app`
  (`--target app`), game folder picker/remembering. See docs/app_bundle.md;
  checks: tools/check_version.py, tools/check_app_bundle.py.
- Game build matches SHA-256 8ed3f9a5... (game.exe, 3,825,725 bytes).
- SwARc is a submodule at SwARc/ (upstream commit 9170ecc, `ignore = dirty`); local
  compatibility changes captured in `patches/swarc-local.patch`.
- SwARc built debug preset with llvm@22; 44/44 ctest pass (2 gfx tests skipped).
- Ghidra headless exports for game.exe and both DLLs -> analysis/symbols/{game,2dintmmx,3dfpfpu}/{functions,jumptables}.tsv
  (the lifter's input and the names in crash reports).
- PE symbols -> analysis/symbols/{game,2dintmmx,3dfpfpu}/{exports,imports,pe_info}.tsv.
- Lift of game.exe + 2dintmmx.dll + 3dfpfpu.dll -> generated/ (92 files):
  31936 functions, 1088923 insns, 98 unimplemented sites (all junk/data in
  game.exe: undecodable, aaa, aam, arpl, cli/sti, enter, in/out, etc.);
  zero unimplemented MMX/SSE sites.
- SwARc Win32 HLE extended: kernel32 (local/global alloc, lstr*, CompareString,
  atoms, ini API, SetFileTime, LockFile, GetDiskFreeSpace, FindFirstFile),
  gdi32 stubs, user32 window/class/rect/keyboard/dialog/props/scroll APIs,
  ddraw + IDirectDraw2/3/4, DirectDrawCreate, IDirectDrawSurface7 GetDC/ReleaseDC,
  IDirect3DDevice7 Load + state blocks (Begin/End/Apply/Capture/Delete/Create),
  DirectInput (old dinput.dll shim with DirectX 7 vtable + DirectInputCreateEx),
  DirectMusic CoClass (runtime/dmusic.cpp), legacy Miles sequence/waveOut/RIB
  handlers, Bink (SetFrameRate/DDSurfaceType/SetVolume), D3D7/DirectSound/DirectInput
  imports needed by the game.
- Fixed GetPrivateProfileStringA argument mapping in kernel32_misc.cpp (was
  SIGBUS at guest 0x3FF).
- Boot now passes the DirectX 7 gate, creates the window, sets 800x600x16,
  opens SDL audio, plays Bink movie `Progres.bik` to frame 12/12, records/applies
  D3D7 state blocks, and enters the main render loop calling
  DrawIndexedPrimitive/SetTexture/etc. with no fatal stop (15 s run exits only
  on timeout, pid still rendering).
- Fresh-data-dir provisioning in src/main.cpp creates `drive_c` standard dirs
  and two deterministic 4 KB files (`Windows/win.ini`, `ProgramData/setup.dat`)
  so the game's RNG seed scan succeeds on a clean profile.
- `tools/test_mmx.py`: 5200 Unicorn-oracle checks for lifted MMX helpers
  (movd/movq, paddw, pmullw, pmulhw, punpcklbw/lwd, packuswb, pand/por/pxor,
  psllw/psrlw, reg/imm forms) and verifies lift report has no MMX
  unimplemented sites.
- **Rendering fixed (D3D7 state-block semantics)**: `BeginStateBlock`/`EndStateBlock`
  now record only the states changed while recording and `ApplyStateBlock`
  applies just that delta instead of restoring a full snapshot. The game
  records startup blocks with ZENABLE=0 and applies them every frame; full
  restores were disabling depth/culling and resetting texture/render state,
  which clipped away terrain triangles and hid UI panels/buttons.
- With delta state blocks, full scenes render in-game:
  - main menu island/bridge/water/terrain with no sky holes;
  - Options screen panel, categories, toggles, sliders and V/X buttons
    (H toggles the initial options tutorial help overlay);
  - difficulty dialog panel, radio boxes, wrapped description and V/X buttons;
  - tutorial/gameplay 3D island scene with HUD (portrait/health bars, dialogue
    box, minimap, action icons, compass, inventory portrait) and GDI text.
- Tests: `tools/check_scene_render.py` verifies menu terrain, tutorial/gameplay
  scene/HUD and options V/X buttons; `tools/check_gdi_text.py` verifies the
  difficulty panel text and buttons; `tools/check_cursor.py` checks the
  software cursor under the pointer (now searches near the pointer because
  the brighter scene contains gold UI art).
- Fixed software-cursor/host-pointer mismatch: in DirectDraw exclusive mode
  SwARc now maps the free host pointer absolutely instead of accumulating a
  virtual cursor from (0,0) (unless the game clips/grabs the pointer or
  re-centres with SetCursorPos), and hides the host cursor while an exclusive
  mode window is active. Verified with `EVILISLANDS_TEST_INPUT` pointer event
  and screenshots; `tools/check_cursor.py` asserts the game cursor lands under
  the pointer.

- **Hero moves on mouse click (tutorial island)**. Root cause was audio, not
  input: every game WAV is IMA ADPCM (WAVE format 0x11) and SwARc's
  `MakeWavSource` only took PCM, so `AIL_set_named_sample_file` produced no
  source, the sample never played and its EOS callback (0x6B75E0) never
  fired. The hero's scripted command (type 0x2B) waits on the intro voice
  line's sound handle and keeps the unit flag 0x800000 set until it ends;
  the server move handler 0x66FFF0 skips units with that flag, so every
  ground click (command 0x30) was dropped. Fix: `MakeWavSource` decodes IMA
  ADPCM WAVs with the existing block decoder (test compares against
  libavcodec `adpcm_ima_wav`), and `AIL_set_named_sample_file` now warns
  loudly when a sample cannot be decoded. Game sounds/voice now load.
- Tests: `tools/check_hero_move.py` runs the tutorial flow, clicks the
  ground and checks the camera follows the walking hero (view change
  ~0.36 vs ~0.003 before clicks; pre-fix ~0.002). Scripted input lives in
  `tests/input/tutorial_move.txt`.

- **Tutorial island, first stretch, plays**: hero wakes, intro voice line,
  quest "Odnalezienie ludzi" / objective "Opuść ruiny", tutorial pages
  (camera, quests, game speed, combat, trophies, healing) open and close
  (H or the V/arrow buttons); camera pan (arrows), zoom (PgUp/PgDn), follow
  (Home), rotation (right-drag, Ctrl+arrows); first fight with a wolf cub
  (sword cursor, damage numbers), looting the corpse ("Pazury szczenięcia
  wilka"), casting Leczenie on the hero (HP 35->39, mana 51->36).
- Fixed GDI state on window/memory DCs: SelectObject/SetTextColor/SetBkColor/
  SetBkMode only tracked surface DCs, so GetTextExtentPoint32 on the window
  DC (used by the game to lay out dialogue words) measured with a 16px
  default font -> wide gaps between words. Every DC now has state; window
  DCs reset on ReleaseDC/EndPaint/DeleteDC.
- Dev aids: `<ID>_TEST_INPUT_FOLLOW=1` keeps reading the TEST_INPUT file
  (lines "+d cmd" are relative to when read), `shot <name>` saves the next
  frame, key names accept `_` for spaces (`Left_Ctrl`).
  `tools/ei_drive.sh start|cmd|shot|stop` drives the game interactively
  and logs each command with its run time in `replay.txt`.
- Tutorial continued: second wolf cub, trophies, quick save tutorial
  pages, magic pages 2-4/4. Checked in-game: spell hotkeys (1 picks the
  quick spell, Alt+1 casts it on the hero), Tab quest screen with zone map,
  M minimap toggle, Esc menu, Save (typed name, screenshot preview) and
  Load of a named save, Options pages (tooltips, key names from
  GetKeyNameText), F5/F8 quick save/load (F8 restores HP and position).
  The game reads keys from WM_KEYDOWN/WM_SYSKEYDOWN in its message loop
  (0x457970 -> 0x5F78C0, scan code from lParam bits 16-24), keeps its own
  Alt/Ctrl/Shift flags, and maps scan codes to actions through the
  keyboard.ini table at 0x79BF70 (in-game handler 0x63A560).
- TEST_INPUT accepts `Left_Alt`/`Right_Alt` (SDL names them Option keys on
  macOS). Test: `tools/check_spells_save.py` (1+click and Alt+1 lower the
  mana bar, F5 writes saves/saveq).

- **Music plays** (menu `stream/main.mp3`, in-game tracks). The game's
  music player uses Miles 5.0p's MP3 ASI codec directly through the
  HSAMPLE pipeline (`AIL_set_sample_processor`, ASISTAGE at S+0x144) and
  reads files with winmm mmio. SwARc now provides the codec (libavcodec),
  `RIB_find_file_provider` for ".mp3", larger sample handle blocks and
  `mmioOpenA/Read/Write/Seek/Close`; the startup
  `AIL_set_sample_volume(0)` warning is gone. Dev aid `<ID>_AUDIO_DUMP`
  writes the device output. Test: `tools/check_music.py`.

- **Dialogue speech was silent**: `AIL_decompress_ASI` was a stub returning 0.
  `res\speech.res` holds bare MP3s; the game's sound loader (0x6B8DDF)
  decompresses each through `AIL_decompress_ASI(data, size, ".mp3", &out,
  &outsize, cb)` into a WAV image (callback requests 16 bit / 44100 Hz /
  2 channels) and plays that with `AIL_set_named_sample_file`; on 0 it
  gives up without a message. SwARc now implements it
  (`audio::DecodeToWavFile`, test in `audio_source_test`). Not yet heard in
  the village itself: reaching an NPC by scripted input was blocked by an
  ogre that kills the hero on the way; the real speech.res MP3 data decodes
  to audible PCM through the new path.

- Window size: `GameConfig::window_scale` (SwARc) sizes host windows in
  points per game pixel; the game sets 1.0, so the 800x600 game is an
  800x600-point window on any display (1600x1200 pixels on Retina, scaled
  by the presenter) instead of 400x300 points. `EVILISLANDS_WINDOW_SCALE`
  overrides it (0 = old pixel-for-pixel size); background/test runs keep 0
  because their scripted pointer positions are window points.
- HLE robustness: `GetCursor` (the game's error-dialog wrapper 0x4560D0
  calls it), `GetMessageTime`/`GetMessagePos` (MFC message pump),
  `InitCommonControls` (comctl32 #17), `WinHelpA` (FALSE, no viewer).
  Remaining unhandled imports are referenced only from MFC library code
  the game does not reach (`tools/check_hle.py`).
- Found: the inventory/equipment screen exists only outside the zone
  (between missions, per the game's own help text); in-zone HUD tooltips,
  quest screen, minimap and info panels work.

- Clean exit: the menu's exit used to show "Can't delete state block 1.
  (0x0010F49C) Unrecognized error value." and quit with -1. The game
  releases an extra IDirect3DDevice7 reference and then deletes its state
  blocks; SwARc's Release dropped all state blocks on every Release, not
  just the last. Fixed; `tools/check_exit.py` clicks Exit and requires
  ExitProcess(0) with no message box.
- Window title "Evil Islands" (`GameConfig::window_title`; the game
  creates its window untitled, and still reads back its own empty title).
- Frame cap: `GameConfig::max_fps = 60` (SwARc `gfx::SetFrameLimit`, in
  the shared present path; `EVILISLANDS_MAX_FPS=<fps>`, 0 = none).
  `check_exit.py` verifies it at 25 fps.
- Performance: `build/debug` runs ~42 fps in the menu and
  tutorial; `build/release` (RelWithDebInfo) holds a
  steady 60 fps (median 16.7 ms, display-limited). The difference is that
  SwARc gives `-O2` to lifted code/x87/coremath/some gfx but everything
  else (dispatcher, Win32/d3d7 HLE, most of `gpu_device.cpp`) was `-O0`.
  Optimised profile (main thread): ~64% lifted game code, ~18% x87 +
  SoftFloat TLS (`StoreIntValue` FIST/FISTP), ~6% GPU in-flight throttle.
- `tools/run_checks.sh [--release|--debug] [--no-game]` runs all regression
  checks (instant: `test_mmx.py`, `check_hle.py`, `eisave/check_formats.py`;
  game: `check_exit`, `check_music`, `check_cursor`, `check_gdi_text`,
  `check_scene_render`, `check_hero_move`, `check_spells_save`,
  `check_camera_volume`). The build dir is selected with `EI_BUILD_DIR`
  (default `build/release`).
- Build dirs (CMakePresets.json): `build/debug` (Debug, -O0 -g) for quick
  prototyping; `build/release` (RelWithDebInfo, -O2 -g) for gameplay and perf
  checks. `cmake --preset release && cmake --build --preset release`
  (`--preset debug` likewise; `cmake --build --preset app` makes
  `build/release/Evil Islands.app`). Run: `cd build/release && ./evilislands
  ../../original`.
- Scripted input check `check_camera_volume.py` (explicit `shot` markers, no
  frame-mtime timing): edge pan + double-click portrait recentre, wheel zoom,
  right-button drag camera rotation (relative `move` while right held),
  Options Dźwięk music slider drag. `TEST_INPUT wheel up|down` and
  `doubleclick [left|right]` added for this. Passes on debug and release.
- `tools/check_unimplemented.py`: 98 unimplemented lifted sites live in 77
  functions that no lifted function calls directly (Ghidra catalog false
  starts/data); fatal only via an indirect call to those addresses.
- macOS window: bottom corners square (`gfx::SetUpHostWindow`, AppKit
  per-corner radii), top corners keep the system radius on the title bar;
  SwARc test `host_window_test`.
- Performance assessment (release build, M1 Pro, 800x600, 60 fps): ~0.69 of
  one core (~11.5 ms CPU per frame, all on the game's main thread), GPU
  ~10-15% above the desktop baseline. Main thread: ~44% lifted game
  logic, ~21% the game's software T&L (3dfpfpu.dll GetTLPipeline: draws
  are pre-transformed XYZRHW, FVF 0x1C4), ~21% exact x87 model (mostly
  FIST through SoftFloat, 8% TLS lookups), ~7% a GPU readback stall each
  frame (software cursor save-under Blt from the back buffer), ~6% other
  HLE. ~214 draws/frame. Uncapped is still 60 (Metal has no mailbox;
  presents are tied to the 60 Hz display).
- x87 FIST fast path (SwARc): FIST/FISTP m16/m32/m64 in integers
  (`run::StoreIntCore`, inline `run::StoreI*Fast` in F80 runs) and on
  host doubles (`run::StoreI*D`, roundeven) in double runs; FILD inline.
  Fuzzed against SoftFloat in `x87_fast_test` with planted bugs 18-21.
  Re-lift diff: only the 808 + 520 FIST sites changed. x87 library time
  on the main thread 21% -> ~1%; whole process in-game 0.69 -> 0.62 of
  one core (menu ~0.65). The main thread is now ~40% lifted software
  T&L (3dfpfpu), the rest the game's own code, gfx Blt pixel loops and
  the cursor readback.

- Native T&L (src/tl, tl.manifest, tools/relift.sh): 3dfpfpu vtable slots
  14 (SoA point transform), 18 (transform + clip outcodes), 34 (record
  rescale to screen), 40 (vertex lighting), 35 (depth alpha), 38 (vertex
  lerp) and 9 (SoA transform + outcodes + projection) replaced by C++ that keeps the guest's binary64
  operation order (x87 at PC=53) and hands non-finite or flag-raising
  work to the lifted body; `EVILISLANDS_TL_CHECK=1` runs both and compares
  (0 mismatches over 65k-262k calls each), `EVILISLANDS_TL_NATIVE=0` runs
  only the lifted code. Frame pacing sleeps with mach_wait_until instead of
  spinning in SDL_DelayPrecise. In-game CPU 0.62 -> 0.41 of one core
  (0.69 before the x87 work), menu ~0.35; main thread running time -35%. Frame intervals now vary about
  +-1.5 ms around 16.67 (were +-0.2 ms with the spin).
- Resolutions and fullscreen. The game renders correctly at 800x600, 1024x768,
  1280x960, 1600x1200 and widescreen (1280x800, 1440x900, 1920x1080 checked by
  screenshot: menu, difficulty dialog, tutorial and the first gameplay scene).
  Pick one with `EVILISLANDS_RESOLUTION=WxH`
  (sets VideoResolution; unset, the registry value wins). The mode list
  offered to the game is `display_modes` in src/main.cpp (4:3 up to 1920x1440,
  wide up to 2560x1440), cut at the desktop size. Normal launches go
  borderless fullscreen at the desktop size, the frame letterboxed with its
  aspect kept; `EVILISLANDS_FULLSCREEN=window|desktop|exclusive` overrides and
  automated runs stay windowed. Cmd+F, Ctrl+Cmd+F and Alt+Enter toggle window
  and fullscreen live (the game sees none of these keys; swap chain and mouse
  mapping survive). Windows are the game's size in points, shrunk to fit the
  screen. The presenter samples nearest at whole-number scales (800x600 on
  Retina is crisp) and linear otherwise. Verified in automated windowed and
  fullscreen runs; mouse clicks in letterboxed fullscreen land correctly.
  Limits: there is no in-game video options list (the game reads only
  VideoResolution from the registry, a restart picks a new one); high modes
  cost CPU per pixel; a single SIGSEGV at 1920x1080 start-up was seen once in
  ~4 runs and not reproduced (not shown to be resolution related).

- Widescreen without stretching (src/widescreen.cpp). The game computes a 4:3
  projection and places its UI in 800x600 units whatever the screen is, so at
  1280x800 the scene, the UI and the loading screens were all 20% too wide.
  Now the camera sees more to the sides, dialogs and the menu keep their shape
  in the middle, the game screen's side panels stand at the screen's edges
  (drawing, texts, tooltips and mouse alike), the camp's screens and the
  loading screens are 4:3 with black sides, and edge scrolling starts at the
  screen's edges. A save made on a wide screen has its preview letterboxed.
  4:3 sizes are unchanged. Check: tools/check_widescreen.py (1280x720 against
  1280x960). SwARc: GameConfig::place_clear, and place_blit may ask for the
  rest of the surface to be black.
- Text descenders (y, j, p, ę) no longer clipped at high resolutions. The
  game scales its fonts with the resolution and draws each line into a rect
  about |lfHeight| tall without DT_NOCLIP. GDI clipping now widens a rect
  shorter than one font cell to the cell (a deliberate deviation from strict
  GDI, see gdi_metrics.h). lfHeight follows the Windows sign rule, and
  GetTextMetricsA/GetCharWidthA report the selected font's real metrics.
  Check: check_text_descenders (800x600 and 1280x800).
- Double clicks follow Windows' rules (same button, window, 500 ms, ±2 px; the
  completing press starts a new sequence) instead of SDL's running click
  count. "Click a row, then double-click it" was misdetected, which likely
  broke key rebinding (double-click a binding, it turns red, press a key).
  Not confirmed with a real mouse. Check: check_keymap.

- Cursor lag and the wait-cursor ("beachball") fixed. The game draws its own
  pointer into its frame (cursor object at 0x7C7BD8, per-frame draw 0x5E54A0
  after the 3D scene, composed as (background AND mask) OR colour; a second
  routine, 0x5E5690, draws it on its own thread every 41 ms while a level
  loads), so it showed the pointer position read at the start of the frame
  plus the pacing sleep, the vsync and the compositor: about 30-55 ms behind
  the mouse (measured: first cursor read to present 13 ms median, 9 ms of it
  the frame-pacing sleep), and frozen during loads. Now the OS cursor is made
  from the game's own image and hot spot (src/ei_cursor.cpp, SwARc
  `GameConfig::host_cursor`/`skip_blit`, docs in SwARc
  platforms/win32/docs/host_cursor.md) and follows the pointer at display
  rate; the game's own blits of it are skipped while it is shown. Automated
  runs keep the game's cursor (`EVILISLANDS_HOST_CURSOR=1` forces the host
  one, `=0` the game's), so check_cursor still checks the game's position.
  The wait cursor: the guest runs on the main thread and a level load made no
  message calls or presents for up to 1 s (tutorial island, 4.6 s into a new
  game; no 2 s gap was reproduced, the user's machine is slower under load),
  so no events were served. SwARc's import dispatcher now calls a platform
  service hook every 256 imports that pumps the events (queued for the game
  as Windows would) when 40 ms passed without a pump; worst gap 1027 ms ->
  137 ms. Checks: check_host_cursor, check_responsive, test_ei_cursor, SwARc
  `host_cursor` ctest. Not verified by eye here (the OS cursor is not in
  screenshots): how the cursor feels, its size in fullscreen and after Cmd+F.
- Rare start-up crash (about 1 launch in 25, `SIGSEGV: host fault at
  0x1xxxxx000`, inside `IDirect3D7::CreateDevice`) fixed. Metal's
  `newCommandQueue` calls `backtrace()`, a frame-pointer walk; on the guest
  main thread's `makecontext` stack the walk reads the word at the very top
  of the stack, a page that is unmapped in some address-space layouts.
  SwARc's `RunOnStack`/`NewCoroutine` now keep a zeroed 256-byte tail of the
  stack unused, so the walk meets a null frame record. Test: SwARc
  `run_on_stack_backtrace` (stack below an unmapped page; segfaulted before).
  40 launches under CPU load: 2 crashes before; 100 after: 0.
- `tools/check_music.py` was flaky (envelope correlation 0.59-0.95). The game
  is right: the music is sample-exact in every run. The menu also mixes
  sporadic ambient sounds (the same few samples at random times) over it and
  the 50 ms envelope phase against the file was arbitrary; "no audio" came
  from a fixed 14 s timeout. The check now waits for the music onset plus
  7 s, compares the waveform in half-second blocks (median >= 0.6; unrelated
  audio is about 0, the music 0.83-0.96): 20 of 20 runs pass, 10 of them
  under load.

- Frame pacing locked to the display. Presents used to follow a 60 Hz timer
  while the display (here a 120 Hz ProMotion panel) refreshes on its own
  clock; the two drifted in and out of phase, and near phase timing noise
  put frames on either side of a vsync: shown for 1 and 3 refreshes in turn
  (judder, 110 of 7,214 frames in 2 min, in bursts). SwARc now follows the
  window's display with a CoreVideo display link (gfx/display_clock.h) and
  presents each frame half a refresh before a vsync, a whole number of
  refreshes apart (gfx/vsync_grid.h): 2 of 7,213 off the cadence (one
  hiccup), every frame shown. `pacing = timer` brings the old behaviour
  back; caps that do not fit the refresh rate within 1% (60 fps on
  75/144 Hz, 25 fps on 120 Hz) fall back to it. `fps_report` prints the cadence. Tests: SwARc `vsync_grid`
  (arithmetic, simulated display). docs/settings.md, "Frame pacing".
- Settings file. Every switch (35 of them: resolution, fullscreen,
  frame cap, pacing, test and debug hooks) is a setting declared next to
  where it is read (SwARc runtime/settings.h, `DeclareSettings`) and read
  with `Env()`: the environment variable `EVILISLANDS_<NAME>` wins, else
  `~/Library/Application Support/evilislands/evilislands.ini`, else the
  default. The first start writes the file with every setting commented
  out and explained; `evilislands --settings` lists values and sources;
  `EVILISLANDS_SETTINGS_FILE` picks another file or none. The game's own
  `getenv` reads (game dir, resolution, T&L switches, trace, background)
  moved onto it. Tests: SwARc `settings` (precedence, syntax, template),
  `tools/check_settings.py` in run_checks (every read setting declared,
  no stray getenv, check scripts use real names). docs/settings.md.
- App icon and disk image. `resources/icon.png` (1024x1024, a cut-out
  dragon on transparency, used as it is); the bundle uses it before the icon in game.exe (`-DEI_ICON=` overrides).
  `cmake --build --preset dmg` packs the app with an Applications link
  (`cmake/make_dmg.py`), then verifies, mounts and checks the signature.
  docs/app_bundle.md.
- Full-screen movies: the two startup logos, the new game's intro and the
  story movies. The game plays them only when its `Video` option is not 0,
  which starter.exe (not run here) sets: `src/movies.cpp` makes 0 into 2 (as
  wide as the screen) at startup. `startup_logos = off` leaves out the logos
  only; Esc (or Space) skips the movie playing. SwARc: `BinkDoFrame` sets
  LastFrameNum to the frame it did (it stayed one short, so the player
  never ended); `GameConfig::place_blit` lets the game fit the 4:3 logo to a
  wide screen's height (DirectDraw fails a blit that leaves the surface, so
  only its sound played). Tests: SwARc `bink`, `tools/check_movies.py`.
- Polish letters in typed text (save names). The game's UI takes only
  WM_CHAR (0x457970 -> 0x5F7B40; WM_SYSCHAR goes to DefWindowProc), and
  TranslateMessage made WM_CHAR from a US-layout table, so Option+A
  (Alt on the host) gave WM_SYSCHAR 'a' and no "ą". Now the host's text
  input (SDL_StartTextInput on the game's windows) makes the printable
  WM_CHARs of host keys, in Windows-1250 (ą = 0xB9); TranslateMessage
  keeps control characters, WM_SYSCHAR and TEST_INPUT's keys. Held keys
  repeat (SDL_HINT_MAC_PRESS_AND_HOLD=0, no accents menu). TEST_INPUT
  gained `text <utf8>` ('_' for a space). Tests: SwARc `win32_text`
  (Windows-1250 round trip, Polish letters), `tools/check_save_name.py`
  (types "zażółć ĘŚĄ Łńx", finds it in info.sav as Windows-1250).
- DXT textures. `PixelFormatFromFormat` (SwARc ddraw.cpp) built the FOURCC
  from the wrong byte, so EnumTextureFormats offered "EXT0".."IXT0" and the
  game, finding no DXT1/DXT3, unpacked every compressed texture to 16 bits
  (its fallback by the masks in the .mmp header). Fixed; the game's own
  textures now load compressed. SwARc test: `ddraw_format`.
- Mipmapping. `IDirect3DDevice7::Load` (SwARc ddraw.cpp) copied only a
  texture's top level, so with the game's `Mipmapping` = 1 distant terrain
  was black, the hero and sparks magenta. It now copies every level both
  textures have, the rectangle halved per level. SwARc test: `ddraw_load`.
- The game's graphics options of starter.exe (not run here) are in the
  registry file, `<data dir>/registry.txt` (little-endian hex; edit it with
  the game closed). Checked by screenshot: `texturequality` is the number of
  top mip levels skipped (0 = full size), `mipmapping` 1, `filtering` 0
  point / 1 bilinear / 2 trilinear (needs mipmapping), `shadowquality` 0 no
  shadows at all / 1 hard / 2 soft edges. Shadows are drawn by the game in
  software; all of them on cost half the frame rate until the next item.
- Shadow speed. At the village gate, 1280x800, all shadows on, soft edges:
  29 -> 60 fps (uncapped, the median frame 29.0 -> 12.8 ms). The game redrew
  some 58 shadows a frame, all but the walking units' unchanged: it keeps a
  static object's shadow for 10 s, but not near a flickering light or with
  one non-static part. `src/shadow_cache.cpp` wraps the shadow function
  (0x51CE60, `replace` in game.manifest) and redraws one only when the
  object, its parts or the light's direction (by 0.1-0.2 degrees) changed;
  `EVILISLANDS_SHADOW_CACHE=0` is the game's own way. Test:
  `tools/check_shadows.py`. Also: SwARc uploads a texture from its first use
  on (the shadows' staging texture was uploaded, and the render pass split,
  for every shadow; tests `ddraw_load`, `ddraw_format`), and while the host
  cursor is shown the game's cursor routine (0x5E54A0, `src/ei_cursor.cpp`)
  no longer reads the frame back, which waited for the GPU every frame.
  Measured in that one scene only.
- All graphics options on at once (soft shadows, full textures, trilinear,
  32-bit colour, antialiasing, the lighting options, lod 120/120), village
  gate, 1280x800: 60 fps, 10.8-11.7 ms main-thread CPU a frame (9.7-10.5
  without the last four). At 2560x1600: 14.4-14.7 ms, 68-69 fps uncapped
  (12.8 ms, 77 fps without). Measured in that one scene.
- 32-bit colour (`videocolordepthinbits` = 32). The character portrait and the
  message panel came out black: a colour key was compared with the whole
  X8R8G8B8 pixel, whose unused byte the game leaves at 0xFF. It is now
  compared by colour channels only (`gfx::KeyMask`, test `ddraw_format`); the
  host cursor reads the game's 32-bit strip and mask too. The loading screens
  and videos came out purple and half as wide: BinkDDSurfaceType always
  answered 565; it now asks the surface. They are drawn straight to the
  primary, which screenshots missed: SHOT_EVERY also saves those images, as
  front_NNNNN.bmp. Looked at in 32 bits: menu, options, loading, the
  village's panels, Esc menu, global map, equipment, skills. The depth buffer
  follows the colour depth (16: D16, 32: D24X8) in the game's own code
  (0x4E6CC2); `videozbufferdepthinbits` does nothing. Test:
  `tools/check_color32.py`.
- Antialiasing (`antialiasing` = 2): D3D7's ANTIALIAS render state draws the
  back buffer multisampled (4x, else 2x), resolved at the end of every pass
  (SwARc gpu_device.cpp). Cut-out leaves are not smoothed (their edges are in
  the texture). The game clips the scene at the pixel centres of the first
  column and row, so ff.vert moves such vertices out by half a pixel when
  multisampling; without it the background shows as a line there. Tests:
  `gfx_msaa`, `tools/check_antialias.py`.
- Terrain detail: `lod1`/`lod2` are the distances of the finest and the middle
  mesh; nothing is drawn beyond ~120, so 120/120 is the useful maximum.
- FILD/FISTP m64 copies: MSVC copies 8-byte structs through the x87; the
  lifter folds such a pair into a plain load and store
  (`Emitter::FindFildCopies`). Test against Unicorn:
  `tools/test_fild_copy.py`.
- Native replacements in game.exe (`src/fp/`, `src/terrain_shadow.cpp`): the
  frustum test 0x4F16A0, matrix helpers 0x4D9880, 0x4D9AA0, 0x4D9B80, the
  self-shadow ray 0x6C92C0. `EVILISLANDS_TL_CHECK=1` compares them with the
  lifted code; besides the game (`tools/check_fp_native.py`,
  `tools/check_options.py`) the first four were run on 1.8 million random
  inputs, 0 differences (one-off, not kept as a test).
- What the other options do: `specular`, `heroshadow`, `othershadow` and
  `enabledynamiclights` are read by nothing in game.exe.
  `enableselfshadowing` lets hills shade the terrain, `floraspeciallight`
  evens out the light on tree crowns, `enablebloodprintsrelight` relights
  blood stains, `enablewaterwaves` moves the water. Not seen working: blood
  relighting, self-shadowing at low sun (no visible difference by day).
- Optional HD textures (HD Lands 1.4.0), off by default: `hd_textures` = on,
  terrain or off; the pack's two files go into `original/hd/`.
  `src/hd_textures.cpp` merges them with res/textures.res into the data dir
  and links the result in the install overlay. The pack's terrain has no
  fallback masks, so it needs the DXT fix. Its Esc menu labels (a Russian
  picture) are left out. docs/settings.md; test: `tools/check_hd_textures.py`
  (`--no-window` for all but the drawing).
- Skill reset ("Resetuj umiejętności"), not in the original: a button on the
  skills screen (the village shop's and the global map's) puts the shown hero
  back to his starting skills and abilities and frees the experience spent
  since. It is pending until V; X or leaving the screen undoes it. Works for
  companions too; not on the network character screen. `src/skill_reset.cpp`
  wraps the panel's draw (0x6261A0) and press (0x626920) functions
  (`replace` in the new `game.manifest`, read for game.exe only) and uses the
  game's own new-hero setup (0x513DA0) and undo (0x626FA0). Test:
  `tools/check_skill_reset.py`; also looked at in the village shop, at
  1280x800 and after a save and load. Not checked: casting, after a reset,
  a spell the hero is no longer skilled enough to be given.
- **Submodules and a minimal FFmpeg** (2026-12-21): SwARc and FFmpeg are
  git submodules (SwARc at upstream 9170ecc plus patches/swarc-local.patch;
  FFmpeg at tag n9.1, the same sources as the 9.1 tarball built before).
  tools/build_ffmpeg.sh builds FFmpeg out of tree into build/ffmpeg/install
  (LGPL, shared; bink demuxer, bink/binkaudio_rdft/binkaudio_dct/mp3float
  and adpcm_ima_wav decoders, mpegaudio parser, libswscale; no avdevice,
  avfilter, swresample). The adpcm_ima_wav decoder is there only for ctest
  audio_source's reference. CMakeLists.txt puts it first on PKG_CONFIG_PATH,
  drops a cached FFmpeg found elsewhere and stops if any libav* resolves
  outside it: the game, SwARc's libraries and the .app no longer use
  Homebrew's FFmpeg (was /opt/homebrew/opt/ffmpeg, GPL). ctest 61/61 (2 gfx
  skipped).
- INSTALLATION.md: the step-by-step guide for people (game files, where
  things go, updating, uninstalling); README kept compact, with an
  unofficial-project notice at the top.
- Agent docs: AGENTS.md (repository map and workflows) and the skill
  .agents/skills/evil-islands-build/SKILL.md (setup, game files, lift,
  build, checks, app). README has screenshots (docs/screenshots/, from
  saves on days 59 and 63).
- The credits (Autorzy) show their text: SwARc has the RichEdit 2.0 control
  as far as the game uses it (`riched20.cpp`: EM_STREAMIN of RTF through
  `rtf.h`, EM_FORMATRANGE into a surface DC; anything else stops, naming the
  message; RTF it does not model is a warning). The text is drawn unsmoothed,
  as the game asks (SPI_SETFONTSMOOTHING), because its white background is a
  colour key; that setting applies to RichEdit text only. A source colour key
  now matches on the pixel's bits only: at 16 bits 0xFFFFFF never matched
  white. Check: `tools/check_credits.py`, ctest `rtf`.

- Crash after loading a save (2026-12-25, the user's "cyklop2", about one
  load in 8): a bug of the original game. 0x56A990 computes the draw depth
  (+0x30) only for objects on screen; off-screen shadow casters are listed
  with stale heap content, and a NaN there makes the std::sort of the list
  run off its array (comparator 0x574300). `src/draw_depth.cpp` clears NaN
  depths before the lists are filled. 30 loads after the fix: no crash. No
  automated check (it needs that save).

- Endless copies of a wand (2026-12-27, the user's "duplikaty"): GoGo's
  goblin doll sat among the hero's spells (record list +0x760), and each
  press on it on the skills screen added one to the inventory and left it
  there. In the original's code, taking off (0x60FE40) adds the copy first,
  then looks for a wand only among the quick items (+0x740, 0x660C30) and
  removes nothing if it is not there. `src/spell_slot_item.cpp` then removes
  it from the spells. Copies already made stay in their saves. Open: what
  put the doll there (in the user's saves it appears between save7 and the
  autosave savec; no map script or code path that was read does it). Check:
  `tools/check_spell_slot_wand.py` (needs a frozen save).

- Wide screens (2026-12-25, the user's "jaszczur"): no sword cursor over an
  enemy. The screens hand the scene the UI's mouse x, which is relative to
  the 4:3 rectangle, but the scene is looked up in screen pixels, so
  everything under the mouse (objects, ground, the units in a dragged frame)
  was off by the side margin, as was the frame itself. `src/widescreen.cpp`
  moves x back for 0x56C350, 0x5659D0, 0x565790, 0x5656A0 and the frame's
  draw. Check: check_widescreen (frame and walk target).

- Wide screens (2026-12-26, the user's "glowa off"): the head of the orc
  female in the hero's panel hung beside her body. The camera has two stacks
  of matrices: +0x1C (to the screen) for the parts of a model that are all in
  the view, +0x24 (to clip space) for those that cross its edges. Only the
  first was moved with the panel, and her hair is above the screen.
  `src/widescreen.cpp` moves both. Check: check_portrait.

- Map loads (2026-12-28): the second island's take longer (2.0-2.2 s for a
  save, against 1.4-1.8 s for the first island's larger zones; 2.9 s for the
  first entry into gz13k) because of its maps, not of later changes (the
  build of 2026-12-22 takes as long). `src/fp/fp_object_cells.cpp` replaces
  0x5B6A80, which finds the path-finding cells under each object: 224 -> 46 ms
  in a load of gz11k, the whole load 6-8% shorter. The rest is spread over
  many functions. It runs with the x87 at 0x027F there, not 0x0E7F. Check:
  check_fp_native ("object cells").

## Known issues
- Run the game checks one at a time: with several games open at once
  check_spells_save and check_hero_move get too few screenshots and fail
  (2026-12-19; both pass alone).
- HD textures were looked at in the menu, the tutorial's start, the village
  gate, the camp and the global map only.
- 98 unimplemented instruction sites remain in lifted game.exe; all appear to
  be junk/data, but confirm none is reachable during real gameplay.
- Benign trace at startup: `SuspendThread on a running thread is not supported`.
- SwARc ctest `pacing` fails about 1 run in 10 even on an idle machine
  (2/20 and 4/40 on 2026-12-18), and once `write_watch` failed under load;
  both pass when rerun. `pacing` measures wall-clock frame starts; a single
  10-30 ms scheduler stall moves FramePacer's grid (by design) and the
  test's 1-second mean and median then miss their bounds. Neither a
  re-anchored reference nor a precise sleep for the simulated work fixed
  it; the fix is a fake clock for FramePacer in the test.
- `check_keymap.py` failed once in a full run_checks pass on 2026-12-18
  ("run is not rebound to G"); it passed twice right after, run alone.
- `check_hero_move.py` once captured no screenshots at all (no crash
  report; its game output goes to /dev/null); it passed on rerun, and the same
  flow ran 4/4 times to the end with logs kept.
- Warnings for `LoadLibraryA(D3D8.DLL): not provided` are expected (game probes).
- GDI text/fills into memory-backed surface HDCs work and current menu/options/
  difficulty/tutorial UI renders fully; GDI bitmaps/icons, clipping regions,
  coordinate transforms and many 2D primitives remain stubs for screens that
  may use them. Inventory, character and trade screens still need visual
  checks against the original.
- WSOCK32 multiplayer skipped. Bink decoded through FFmpeg in SwARc.
- Tutorial progress in scripted drives: reached the ruins clearing, killed the
  first wolf cub (pause + hover sword cursor, click), looted its claws
  ("Podniosłeś: Pazury szczenięcia wilka"), healing tutorial page shown; quick
  save `saveq` holds this state; from it the hero reaches the village and
  its dialogue (check_village). Not yet checked: inventory, trade and
  character screens.

- `tools/check_village.py` is manual (not in run_checks.sh): its fixed
  click timeline depends on game state; frozen save/settings live in
  <data dir>/checks/village/; the route needs re-recording.

## Next step
- The village and beyond: talk to its people, then the inventory, trade
  and character screens (re-record check_village's route first).
- CPU footprint: the remaining main-thread time is the game's own code
  (~60%), HLE (~18%: Blt, Flip, GDI text) and native T&L (~14%); next the
  cheaper HLE wins (GDI text caching, per-pixel Blt loops). The
  cursor readback stall is left as is (the game composes its cursor on the
  CPU with AND/OR masks; removing it needs a GPU replacement of that
  routine for ~2.5% CPU).
- Frame pacing: confirm by eye on a 60 Hz external display and in
  fullscreen (measured only on the 120 Hz built-in panel, windowed).
- Manual check with real mouse input (no BACKGROUND): left-click walk,
  right-click, double-click (run), camera keys; listen to sound/voice.
- Continue the tutorial with `tools/ei_drive.sh` toward its people
  (quest "Odnalezienie ludzi"): world interaction (NPC talk, items,
  chests), inventory and character screens; turn the walkthrough into
  `tools/check_tutorial.py` from `replay.txt`.
- Manual listening test: music changes (fights, locations), volume options.
