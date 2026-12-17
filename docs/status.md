# Status

## Done
- Game build matches SHA-256 8ed3f9a5... (game.exe, 3,825,725 bytes).
- SwARc cloned at SwARc/ (commit 9170ecc, shallow, gitignored); local
  compatibility changes captured in `patches/swarc-local.patch`.
- SwARc built debug preset with llvm@22; 44/44 ctest pass (2 gfx tests skipped).
- Ghidra headless exports for game.exe and both DLLs -> analysis/swarc/*.functions.tsv + *.jumptables.tsv.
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
- `tools/check_gdi_text.py`: screenshot check that the difficulty panel text
  (Polish cp1250) is rasterised and visible.
- Fixed software-cursor/host-pointer mismatch: in DirectDraw exclusive mode
  SwARc now maps the free host pointer absolutely instead of accumulating a
  virtual cursor from (0,0) (unless the game clips/grabs the pointer or
  re-centres with SetCursorPos), and hides the host cursor while an exclusive
  mode window is active. Verified with `EVILISLANDS_TEST_INPUT` pointer event
  and screenshots; `tools/check_cursor.py` asserts the game cursor lands under
  the pointer.

## Known issues
- 98 unimplemented instruction sites remain in lifted game.exe; all appear to
  be junk/data, but confirm none is reachable during real gameplay.
- Two benign traces at menu/loading: `AIL_set_sample_volume: unknown sample
  handle 00000000()` and `SuspendThread on a running thread is not supported`.
- Warnings for `LoadLibraryA(D3D8.DLL): not provided` are expected (game probes).
- GDI text/fills into memory-backed surface HDCs work, but GDI bitmaps/icons,
  clipping regions, coordinate transforms and many 2D primitives are still
  stubs; some UI button art or screens using those may be incomplete. Options
  and tutorial text layout (word wrap/spacing) should be visually compared
  against the original after recent wrapping changes.
- WSOCK32 multiplayer skipped. Bink decoded through FFmpeg in SwARc.

## Next step
- Continue past the intro tutorial: advance/respond to dialogue and exercise
  character movement/camera/world interaction with scripted input; check the
  next unimplemented imports (advapi32/comctl32/shell32/gdi32 etc.) and fix
  the Miles sample-handle warning.
