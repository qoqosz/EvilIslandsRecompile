# Crash reports

When the game dies (a fatal runtime error, an unhandled guest exception, a
fault in lifted code) it writes a text report to
`<data>/evilislands/crashes/crash-<unix time>-<pid>.txt`
(`~/Library/Application Support/evilislands/crashes/` on macOS) and prints
the same text to stderr, ending with `crash report saved to <path>`.
Hangs are separate (`hangs/`, the watchdog's host stacks).

The report is meant to be enough to diagnose a crash without reproducing
it. The machinery is SwARc's (`SwARc/src/x86/crash_report.{h,cpp}`, generic);
this game only supplies names and context (`src/main.cpp`).

## Sections, in order

1. `FATAL: <message>`: what stopped the process. Often only the symptom:
   for a game that handles its own exceptions the message may be the
   game's `UnhandledExceptionFilter` after its handler itself crashed.
2. Header: `program` (version, git commit; `-dirty` means uncommitted
   changes at configure time), time, pid, uptime, command line, the guest
   thread and the import it was inside.
3. **Faults and raised exceptions**, oldest first. Every host fault
   (SIGSEGV/SIGBUS) that becomes a guest exception, and every
   `RaiseException`, is snapshotted before the guest's handlers run. Each
   entry says how it ended: `NOT FINISHED when the process died` (the
   process died inside its guest handling), `handled by the guest
   (execution continued)` or `(stack unwound to a handler)`. **The first
   unfinished entry is the cause**; the fatal message is its aftermath.
   Full snapshots are printed for every unfinished entry and the last
   three finished ones; the others are one line. A snapshot has:
   - the kind, access (read/write), faulting address;
   - `host pc`: the lifted function the fault happened in and the offset
     (`recomp::gen::f_00700A7C+0xB4`; the guest function is the VA in the
     name) and, for lifted functions, its guest description;
   - the guest registers and eflags. **They are the registers of the last
     spill**: lifted code keeps live registers in host locals, so they can
     be stale. The stack words and ebp chain come from the same Ctx;
   - 64 stack dwords from esp;
   - the guest frame chain (ebp): return address, `module+offset`, lifted
     function `f_<va>+offset` and, with symbol tables, the name;
   - the host frames from the faulting pc up (frame-pointer walk from the
     signal context, so lifted callers appear), up to 64.
4. Guest state of the crashing thread at the fatal point.
5. **HLE call history**: the last 256 HLE calls of the crashing thread
   (newest last) then the last 32 of every other thread. One line per call:
   time before the report, `dll!name(first args...) -> result`, return
   address, `esp` at the call and after the framework popped the
   arguments, and the declared convention (`pop N` stdcall arguments, or
   `cdecl`). A call with `(did not return)` is the one the thread was in
   when it died. Arguments shown are the declared ones, up to four.
   `<-- esp differs ...` marks two consecutive calls of the same import from
   the same return address made with different stack pointers: in a loop that
   means the previous handler popped the wrong number of bytes (the
   `wvsprintfA` bug looked like this); a recursive caller triggers it
   legitimately.
6. Host backtrace at the fatal point (frame-pointer walk, up to 64 frames;
   functions of the runtime that are not exported show under the nearest
   exported symbol).
7. Last 50 warnings (`WarnF`) with their age.
8. Modules (image ranges) and guest threads (stack range, last esp).
9. Context: guest command line, fullscreen mode and scale, the last 24
   files the guest opened (shows the level or save being loaded), and the
   string values of the registry file (resolution and other settings).

Addresses are named from: the module table (`game.exe+0x2EC320`, offsets
from the image base, as in a disassembler of the original), the lifted
function table (the nearest function entry at or below the address:
`f_006EC30F+0x11`) and `analysis/symbols/*/functions.tsv` (Ghidra names,
`FUN_...` mostly) read from the source tree the build was made from. When
that tree is gone the names are simply missing; the VAs remain.

The current zone is not in the report: no global holding the level name has
been identified yet. The recent file opens (`.mob`/`.mpr` paths) stand in.

## Debug trigger

`EVILISLANDS_CRASH_TEST=<dll!name or name>[:<n>]` makes that HLE return the
bad pointer `0xDEAD0000` on its n-th call (default 1; for the main thread's
`HeapAlloc` of 3000 the game dies at once in its CRT). It exists to check that
reports stay useful; leave it unset when playing.

## Costs

The history is a fixed 256-entry array per guest thread (about 20 KB), written
with no locks or allocation: about 12 ns per HLE call on an M-series Mac. The
game makes about 100,000 HLE calls a second in the menu, so the cost is about
0.13% of one core. Fault snapshots cost a few microseconds per guest fault.

## Tests

`ctest -R crash_report` (SwARc `tests/x86/crash_report_test.cpp`) runs a child
process that makes HLE calls, warns, and takes an unhandled fault 20 host
frames deep, and checks the report; a second child checks the ring wrapping.
`crash_report_test --bench` prints the per-call cost.
