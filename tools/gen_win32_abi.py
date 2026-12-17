#!/usr/bin/env python3
"""Regenerate tools/data/win32_abi.tsv, the ground truth for tools/check_hle_abi.py.

Needs network-free local copies of public sources (see docs/status.md):
  --defs DIR     mingw-w64-crt/lib32/*.def   (system DLL exports: Name@N = stdcall
                 with N bytes of arguments, a plain Name = cdecl)
  --headers DIR  mingw-w64-headers/include/{ddraw,d3d,dsound,dinput,dmusic*}.h
                 (COM methods: stdcall, `this` + parameters)
  --original DIR the game folder: decorated exports of mss32.dll, binkw32.dll
                 and mp3dec.asi (_AIL_x@N), read with pefile (use .venv)
Output columns: dll (lower case), name, conv (stdcall|cdecl), nargs, source.
For COM methods dll is "com" and name is Interface::Method; nargs includes `this`.
Only facts (names, argument counts) are written, no game code.
"""
import argparse, re, sys
from pathlib import Path

DEFS = ["kernel32", "user32", "gdi32", "advapi32", "winmm", "shell32", "ole32", "ddraw",
        "dsound", "dinput", "dinput8", "version", "comctl32", "comdlg32", "oleaut32", "wsock32",
        "imm32"]
HEADERS = ["ddraw.h", "d3d.h", "dsound.h", "dinput.h", "dmusici.h", "dmusicc.h", "dmusicf.h"]


def parse_def(path, dll):
    rows = []
    for line in path.read_text(errors="replace").splitlines():
        line = line.split(";")[0].strip()
        if not line or line.startswith(("LIBRARY", "EXPORTS")):
            continue
        tok = line.split()
        ent = tok[0]
        if " DATA" in line and "@" not in ent:  # variables; `Name@N DATA` (the
            continue                            # Interlocked* intrinsics) are functions
        ordinal = next((t[1:] for t in tok[1:] if re.fullmatch(r"@\d+", t)), None)
        name = ent.split("=")[0]
        m = re.fullmatch(r"(.+)@(\d+)", name)
        if m:
            rows.append((dll, m.group(1), "stdcall", int(m.group(2)) // 4, f"{path.name}"))
            base = m.group(1)
        else:
            rows.append((dll, name, "cdecl", "", f"{path.name}"))
            base = name
        if ordinal:  # imports by ordinal appear as #N
            rows.append((dll, "#" + ordinal, rows[-1][2], rows[-1][3], f"{path.name} ordinal of {base}"))
    return rows


def split_args(s):
    depth, cur, out = 0, "", []
    for ch in s:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def parse_headers(path):
    text = path.read_text(errors="replace")
    rows = []
    for m in re.finditer(r"DECLARE_INTERFACE_?\(?\s*\(?\s*(\w+)\s*(?:,\s*\w+)?\s*\)\s*\{(.*?)\n\};", text, re.S):
        iface, body = m.group(1), m.group(2)
        for mm in re.finditer(r"STDMETHOD(?:_\s*\(\s*[^,)]*,\s*(\w+)\s*\)|\s*\(\s*(\w+)\s*\))\s*\(\s*THIS(_)?\s*([^;]*?)\)\s*PURE\s*;", body, re.S):
            args = mm.group(4).strip() if mm.group(3) else ""
            n = 1 + len(split_args(args))
            rows.append(("com", f"{iface}::{mm.group(1) or mm.group(2)}", "stdcall", n, path.name))
    return rows


def pe_exports(orig):
    import pefile
    rows = []
    for fname, dll in [("mss32.dll", "mss32.dll"), ("binkw32.dll", "binkw32.dll"), ("mp3dec.asi", "mp3dec.asi")]:
        p = orig / fname
        if not p.exists():
            sys.exit(f"missing {p}")
        pe = pefile.PE(str(p))
        for e in pe.DIRECTORY_ENTRY_EXPORT.symbols:
            if not e.name:
                continue
            n = e.name.decode()
            m = re.fullmatch(r"_?(.+)@(\d+)", n)
            if m and n.startswith("_"):
                rows.append((dll, n, "stdcall", int(m.group(2)) // 4, f"{fname} export"))
            else:  # undecorated: read the `ret N` of the code (following jmp stubs)
                conv, nargs = undecorated(pe, e.address)
                rows.append((dll, n, conv, nargs, f"{fname} export, from its `ret`"))
    return rows


def undecorated(pe, rva):
    """(conv, nargs) from the first ret of the function at rva: `ret N` = stdcall
    N/4, `ret` = cdecl or no arguments ("any0": the handler must pop 0 or be cdecl),
    unknown if it jumps through a table."""
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    base = pe.OPTIONAL_HEADER.ImageBase
    for _ in range(4):
        for i in md.disasm(pe.get_data(rva, 0x200), base + rva):
            if i.mnemonic == "ret":
                n = int(i.op_str, 0) if i.op_str else 0
                return ("stdcall", n // 4) if n else ("any0", "")
            if i.mnemonic == "jmp":
                if i.op_str.startswith("0x"):
                    rva = int(i.op_str, 16) - base
                    break
                return ("unknown", "")
        else:
            return ("unknown", "")
    return ("unknown", "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--defs", required=True)
    ap.add_argument("--headers", required=True)
    ap.add_argument("--original", required=True)
    ap.add_argument("-o", default=str(Path(__file__).parent / "data" / "win32_abi.tsv"))
    a = ap.parse_args()
    rows = []
    for d in DEFS:
        rows += parse_def(Path(a.defs) / f"{d}.def", d + ".dll")
    for h in HEADERS:
        rows += parse_headers(Path(a.headers) / h)
    rows += pe_exports(Path(a.original))
    seen, out = set(), []
    for r in sorted(rows):
        if r[:2] in seen:  # first source wins (duplicate COM names across headers are identical)
            continue
        seen.add(r[:2]); out.append(r)
    with open(a.o, "w") as f:
        f.write("# dll\tname\tconv\tnargs\tsource  (generated by tools/gen_win32_abi.py; mingw-w64 .def/headers, PE exports)\n")
        for r in out:
            f.write("\t".join(map(str, r)) + "\n")
    print(f"{len(out)} rows -> {a.o}")


main()
