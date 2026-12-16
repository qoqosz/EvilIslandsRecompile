# Status

## Done
- Game build matches SHA-256 8ed3f9a5... (game.exe, 3,825,725 bytes).
- SwARc cloned at SwARc/ (commit 9170ecc, shallow, gitignored).
- SwARc built debug preset with llvm@22; 44/44 ctest pass (2 gfx tests skipped).
- Ghidra headless exports for game.exe and both DLLs -> analysis/swarc/*.functions.tsv + *.jumptables.tsv.
- PE symbols -> analysis/symbols/{game,2dintmmx,3dfpfpu}/{exports,imports,pe_info}.tsv.
- First lift of game.exe -> generated/ (87 cpp, 147 MB): 30519 functions, 1038209 insns, 98 unimplemented sites.

## Known issues
- 98 unimplemented instructions in lifted game.exe (aaa, sti, les, outsd, undecodable; check reachability).
- dinput.dll (DirectInputCreateEx) not in SwARc (only dinput8); add shim or hook.
- WSOCK32 multiplayer skipped. Bink via FFmpeg.
- DLLs not lifted yet (symbols staged).

## Next step
- Lift DLLs with recomp_lift --module and record unimplemented sites.
- Write GameConfig/main.cpp + lifter.manifest overrides; try first boot under SwARc runtime.
