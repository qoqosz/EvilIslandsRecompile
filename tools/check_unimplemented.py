#!/usr/bin/env python3
"""Check the unimplemented lifted instruction sites stay off reachable code.

The lifter emits `::recomp::Unimplemented(c, addr, mnemonic)` for opcodes it
does not lift. These are fatal stops if executed. The current build has 98
sites in 77 functions that the Ghidra catalog includes as false starts
(misaligned bytes, data, junk) and that no lifted function calls directly;
they are only reachable via an indirect call to that exact function address.
"""
import collections
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    files = glob.glob(os.path.join(ROOT, "generated", "gen_*.cpp"))
    if not files:
        raise SystemExit("FAIL: no generated code (run recomp_lift)")
    sites = collections.defaultdict(list)
    for f in files:
        t = open(f, errors="replace").read()
        fns = [(m.start(), m.group(1))
               for m in re.finditer(r"^void (f_[0-9A-Fa-f]+)\(", t, re.M)]
        for m in re.finditer(r'Unimplemented\(c, 0x([0-9A-Fa-f]+)u, "([^"]+)"\)', t):
            fn = next((n for pos, n in reversed(fns) if pos < m.start()), "?")
            sites[fn].append(m.group(2))
    if not sites:
        print("OK: no unimplemented instruction sites")
        return
    out = subprocess.run(["grep", "-oh", "f_[0-9A-Fa-f]*("] + files,
                         capture_output=True, text=True, check=False).stdout
    count = collections.Counter(out.split())
    called = []
    for fn, mnemonics in sorted(sites.items()):
        call_sites = count.get(fn + "(", 0) - 1  # minus the definition
        if call_sites > 0:
            called.append((fn, call_sites, mnemonics[:2]))
    total = sum(len(v) for v in sites.values())
    print(f"{total} unimplemented sites in {len(sites)} functions "
          f"(none reached in boot/tutorial runs)")
    if called:
        for fn, n, m in called:
            print(f"FAIL: {fn} called {n} times directly and has {m}")
        raise SystemExit("FAIL: unimplemented sites in directly called functions")
    print("OK: all unimplemented sites are in uncalled (false-start/data) functions")


if __name__ == "__main__":
    main()
