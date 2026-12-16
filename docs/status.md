# Status

## Done
- Phase 0: repo scaffold, venv (pefile/capstone/unicorn), original/ copied (untracked).
- Game build matches SHA-256 8ed3f9a5... (game.exe, 3,825,725 bytes).
- analysis/imports.txt: sections + imports per DLL.
- SwARc cloned at SwARc/ (commit 9170ecc, shallow, gitignored).
- Plan updated for SwARc: skip multiplayer/WSOCK32, Bink via FFmpeg, old dinput.dll gap noted.

## Missing build deps
- llvm@22 (brew install llvm@22). Ninja is /usr/local/bin/ninja.

## Next step
- Install llvm@22, build SwARc debug preset with RECOMP_LLVM_ROOT=/opt/homebrew/opt/llvm@22, run ctest.
- Run SwARc tools/ghidra ExportFunctions.java + ExportJumpTables.java on game.exe (needs Ghidra headless, JDK 25).
- Lift game.exe + DLLs with recomp_lift, start GameConfig + manifest.
