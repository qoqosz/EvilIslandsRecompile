#!/usr/bin/env python3
"""Call-site evidence for the calling convention of every import (needs original/; use .venv).

For each call of an import in game.exe, 2dintmmx.dll and 3dfpfpu.dll (direct
`call [iat]`, or a call/jmp through an import thunk `jmp [iat]`), record what
the caller does right after the call: `add esp, N` => the callee left its N
bytes of arguments for the caller (cdecl, N/4 arguments), nothing => stdcall
(or no arguments). Also the number of pushes in the straight-line code just
before the call (an upper bound on the arguments for a stdcall function:
earlier pushes may belong to an outer call).
Writes TSV: dll, name, sites, sites_cleanup, cleanup_args (set), pushes (set).
Usage: .venv/bin/python tools/audit_callsites.py [original-dir] > out.tsv
"""
import sys, struct, collections
from pathlib import Path
import pefile, capstone

orig = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "original")
FILES = ["game.exe", "2dintmmx.dll", "3dfpfpu.dll"]
res = collections.defaultdict(lambda: {"sites": 0, "clean": 0, "cargs": set(), "push": set()})


def analyse(fname):
    pe = pefile.PE(str(orig / fname))
    base = pe.OPTIONAL_HEADER.ImageBase
    iat = {}
    for imp in pe.DIRECTORY_ENTRY_IMPORT:
        dll = imp.dll.decode().lower()
        for i in imp.imports:
            iat[i.address] = (dll, i.name.decode() if i.name else f"#{i.ordinal}")
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    md.detail = True
    insns = []  # (addr, mnem, op_str, size, bytes)
    for s in pe.sections:
        if not s.Characteristics & 0x20000000:
            continue
        data = s.get_data()
        va = base + s.VirtualAddress
        off = 0
        while off < len(data):
            got = False
            for i in md.disasm(data[off:off + 0x4000], va + off):
                insns.append((i.address, i.mnemonic, i.op_str, i.size, bytes(i.bytes)))
                off = i.address + i.size - va
                got = True
            if not got:
                off += 1
            elif off < len(data) and False:
                pass
    # import thunks: jmp dword ptr [iat]
    thunk = {}
    for a, m, o, sz, b in insns:
        if m == "jmp" and b[:2] == b"\xff\x25":
            t = struct.unpack("<I", b[2:6])[0]
            if t in iat:
                thunk[a] = iat[t]
    for n, (a, m, o, sz, b) in enumerate(insns):
        tgt = None
        if m == "call":
            if b[:2] == b"\xff\x15":
                t = struct.unpack("<I", b[2:6])[0]
                tgt = iat.get(t)
            elif b[0] == 0xE8:
                tgt = thunk.get((a + 5 + struct.unpack("<i", b[1:5])[0]) & 0xFFFFFFFF)
        if not tgt:
            continue
        r = res[tgt]
        r["sites"] += 1
        nxt = insns[n + 1] if n + 1 < len(insns) else None
        if nxt and nxt[1] == "add" and nxt[2].startswith("esp, ") and nxt[0] == a + sz:
            try:
                v = int(nxt[2][5:], 0)
                r["clean"] += 1
                r["cargs"].add(v // 4)
            except ValueError:
                pass
        p, k = 0, n - 1
        while k >= 0 and insns[k][1] in ("push", "mov", "lea", "xor", "or", "and", "add", "sub", "movzx", "movsx", "fld", "fstp", "fild", "neg", "not", "inc", "dec", "cdq", "shl", "shr", "sar", "imul", "fmul", "fadd", "fsub", "fxch", "fnstcw", "fldcw", "fistp", "fst", "test", "cmp", "sbb", "pop", "xchg", "nop", "fld1", "fldz", "fchs", "fabs", "cwde"):
            if insns[k][1] == "push":
                p += 1
            k -= 1
        r["push"].add(p)


for f in FILES:
    analyse(f)
print("# dll\tname\tsites\tsites_cleanup\tcleanup_args\tpushes_before")
for (dll, name), r in sorted(res.items()):
    print("\t".join(map(str, [dll, name, r["sites"], r["clean"],
                             ",".join(map(str, sorted(r["cargs"]))),
                             ",".join(map(str, sorted(r["push"])))])))
