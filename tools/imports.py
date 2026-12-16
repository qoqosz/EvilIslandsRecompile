#!/usr/bin/env python3
"""List imports by DLL, sections, and basic stats for original/ binaries."""
import sys, pefile
from pathlib import Path

root = Path(__file__).resolve().parent.parent / "original"
for name in sys.argv[1:] or ["game.exe", "2dintmmx.dll", "3dfpfpu.dll", "binkw32.dll", "mss32.dll"]:
    p = root / name
    pe = pefile.PE(str(p))
    print(f"\n== {name} ({p.stat().st_size} bytes) ==")
    for s in pe.sections:
        print(f"  {s.Name.rstrip(b'\\0').decode(errors='replace'):8s} va={s.VirtualAddress:#x} size={s.Misc_VirtualSize:#x}")
    if hasattr(pe, "DIRECTORY_ENTRY_IMPORT"):
        for dll in pe.DIRECTORY_ENTRY_IMPORT:
            names = [i.name.decode() if i.name else f"ord#{i.ordinal}" for i in dll.imports]
            print(f"  {dll.dll.decode()} ({len(names)}): {', '.join(names)}")
