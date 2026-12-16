#!/usr/bin/env python3
"""Compare game.exe imports with HLE handlers registered in SwARc sources."""
import re, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src = root / "SwARc/platforms/win32/src/win32"
handlers = set()
for p in src.glob("*.cpp"):
    for m in re.finditer(r'HLE(?:_NAMED(?:_X)?|64)?\s*\(\s*"([^"]+)"\s*,\s*("([^"]+)"|[A-Za-z0-9_:]+)', p.read_text()):
        dll = m.group(1).lower()
        name = m.group(3) if m.group(3) else m.group(0).split(",", 2)[1].strip()
        handlers.add((dll, name))
imports = []
for line in (root / "analysis/symbols/game/imports.tsv").read_text().splitlines()[1:]:
    c = line.split("\t")
    if len(c) >= 3:
        imports.append((c[1].lower(), c[2]))
missing = [(d, n) for d, n in imports if (d, n) not in handlers]
skipped = {"wsock32.dll"}
by = {}
for d, n in missing:
    by.setdefault(d, []).append(n)
for d in sorted(by):
    tag = " (SKIP)" if d in skipped else ""
    print(f"{d}{tag} ({len(by[d])}): {', '.join(by[d])}")
print(f"\n{len(imports)} imports, {len(missing)} without handler ({sum(len(v) for k,v in by.items() if k not in skipped)} to do)")
