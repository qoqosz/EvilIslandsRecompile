#!/usr/bin/env python3
"""Lifter test: FILD m64 / FISTP m64 pairs that copy 8 bytes (Unicorn oracle).

MSVC copies 8-byte structs with fild/fistp. The lifter folds such a pair into
a plain 8-byte load and store (Emitter::FindFildCopies). This builds a few
functions as machine code with pairs it must fold and ones it must not
(memory written between, address register changed, other x87 work between,
nested pairs, pairs inside a floating-point run), wraps them in a minimal PE,
lifts that with recomp_lift, runs the lifted C++ and Unicorn on the same random
memory and compares memory, registers and the x87 stack (tags, TOP).

  tools/test_fild_copy.py            (needs unicorn: the venv of run_checks.sh)
"""
import ctypes
import os
import random
import struct
import subprocess
import sys
import tempfile

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBP, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDI, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_ESP,
                               UC_X86_REG_FPSW, UC_X86_REG_FPTAG)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))
LIFT = os.path.join(BUILD, "swarc/tools/lifter_x86/recomp_lift")
BASE = 0x400000
TEXT = BASE + 0x1000

HEAD = bytes.fromhex("8B4C2404" "8B542408")  # mov ecx,[esp+4]; mov edx,[esp+8]
RET = b"\xC3"
FUNCS = {
    # fild [ecx]; mov eax,[ecx+8]; fistp [edx]; mov [edx+8],eax
    "copy_with_load": HEAD + bytes.fromhex("DF29" "8B4108" "DF3A" "894208") + RET,
    # adjacent pairs with displacements
    "adjacent": HEAD + bytes.fromhex("DF6910" "DF7A18" "DF29" "DF3A") + RET,
    # the source is written between: the old value must be stored (no fold)
    "write_between": HEAD + bytes.fromhex("DF29" "C70178563412" "DF3A") + RET,
    # the address register changes between (no fold)
    "reg_between": HEAD + bytes.fromhex("DF29" "8BCA" "DF39") + RET,
    # nested: fild a; fild b; fistp x; fistp y
    "nested": HEAD + bytes.fromhex("DF29" "DF6908" "DF7A08" "DF3A") + RET,
    # other x87 work between (no fold): fild; fld st0; fistp [edx+8]; fistp [edx]
    "fp_between": HEAD + bytes.fromhex("DF29" "D9C0" "DF7A08" "DF3A") + RET,
    # a copy among float arithmetic: fld [ecx+0x20]; fmul [ecx+0x24]; fstp [edx+0x20];
    # fild [ecx]; fistp [edx]; fld [ecx+0x28]; fadd [ecx+0x2c]; fstp [edx+0x28]
    "in_fp_run": HEAD + bytes.fromhex("D94120" "D84924" "D95A20" "DF29" "DF3A"
                                      "D94128" "D8412C" "D95A28") + RET,
    # a loop of copies with a counter (flags and registers around them)
    "loop": HEAD + bytes.fromhex("33F6" "DF29" "83C108" "DF3A" "83C208" "46" "83FE04" "7CF0") + RET,
}


def pe(code):
    hdr = bytearray(0x200)
    hdr[0:2] = b"MZ"
    struct.pack_into("<I", hdr, 0x3C, 0x40)
    hdr[0x40:0x44] = b"PE\0\0"
    # IMAGE_FILE_HEADER: machine, sections, time, symtab, nsyms, optsize, characteristics
    struct.pack_into("<HHIIIHH", hdr, 0x44, 0x14C, 1, 0, 0, 0, 0xE0, 0x102)
    # Optional header, written field by field (PE32).
    opt = struct.pack("<HBBIIIIIII", 0x10B, 6, 0, 0x200, 0, 0, 0x1000, 0x1000, 0x1000, BASE)
    opt += struct.pack("<IIHHHHHHIIIIHHIIIIII", 0x1000, 0x200, 4, 0, 0, 0, 4, 0, 0, 0x2000, 0x200,
                       0, 3, 0, 0x100000, 0x1000, 0x100000, 0x1000, 0, 16)
    opt += bytes(16 * 8)
    assert len(opt) == 0xE0, len(opt)
    hdr[0x58:0x58 + len(opt)] = opt
    sec = 0x58 + 0xE0
    hdr[sec:sec + 8] = b".text\0\0\0"
    struct.pack_into("<IIIIIIHHI", hdr, sec + 8, 0x1000, 0x1000, 0x200, 0x200, 0, 0, 0, 0,
                     0x60000020)
    body = bytearray(0x200)
    body[:len(code)] = code
    return bytes(hdr) + bytes(body)


def build_image():
    code = bytearray()
    addrs = {}
    # entry: calls every function, so the lifter finds them
    names = list(FUNCS)
    entry_len = 5 * len(names) + 1
    off = entry_len
    for n in names:
        addrs[n] = TEXT + off
        off += len(FUNCS[n])
    for i, n in enumerate(names):
        code += b"\xE8" + struct.pack("<i", addrs[n] - (TEXT + 5 * i + 5))
    code += RET
    for n in names:
        code += FUNCS[n]
    return bytes(code), addrs


HARNESS = r'''
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <sys/mman.h>
#include "x86/lifted.h"
#include "x86/x87.h"
namespace recomp {
uint8_t* g_guest_base = nullptr;
void Unimplemented(Ctx&, uint32_t va, const char* what) { std::printf("unimplemented %08X %s\n", va, what); std::abort(); }
void BadJump(Ctx&, uint32_t from, uint32_t to) { std::printf("bad jump %08X -> %08X\n", from, to); std::abort(); }
}
#include "gen_000.cpp"
using namespace recomp;
// argv: function VA; stdin: 0x2000 bytes of memory at 0x10000 (src 0x10000, dst 0x11000), cw
int main(int argc, char** argv) {
  uint32_t va = std::strtoul(argv[1], 0, 16);
  uint32_t cw = std::strtoul(argv[2], 0, 16);
  g_guest_base = (uint8_t*)mmap(nullptr, 1 << 24, PROT_READ | PROT_WRITE, MAP_ANON | MAP_PRIVATE, -1, 0);
  if (std::fread(g_guest_base + 0x10000, 1, 0x2000, stdin) != 0x2000) return 2;
  Ctx c{};
  x87::Init(c.fpu);
  c.fpu.cw = cw;
  c.esp = 0x9000;
  c.ebx = 0x1111; c.ebp = 0x2222; c.esi = 0x3333; c.edi = 0x4444; c.eax = 0x5555;
  uint32_t ret = 0x400FFF;
  std::memcpy(g_guest_base + 0x9000, &ret, 4);
  uint32_t src = 0x10000, dst = 0x11000;
  std::memcpy(g_guest_base + 0x9004, &src, 4);
  std::memcpy(g_guest_base + 0x9008, &dst, 4);
  void (*fn)(Ctx&) = nullptr;
#define F(a) if (va == 0x##a) fn = gen::f_##a;
  FUNCS_HERE
  fn(c);
  uint32_t regs[8] = {c.eax, c.ecx, c.edx, c.ebx, c.esp, c.ebp, c.esi, c.edi};
  std::fwrite(regs, 4, 8, stdout);
  uint32_t fp[2] = {x87::StatusWord(c.fpu), x87::TagWord(c.fpu)};
  std::fwrite(fp, 4, 2, stdout);
  std::fwrite(g_guest_base + 0x10000, 1, 0x2000, stdout);
  return 0;
}
'''


def unicorn_run(code, va, mem, cw):
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(0x400000, 0x2000)
    uc.mem_write(TEXT, code)
    uc.mem_write(0x400FFF, b"\xF4")
    uc.mem_map(0x10000, 0x2000)
    uc.mem_write(0x10000, mem)
    uc.mem_map(0x8000, 0x2000)
    uc.mem_write(0x9000, struct.pack("<III", 0x400FFF, 0x10000, 0x11000))
    uc.reg_write(UC_X86_REG_ESP, 0x9000)
    for r, v in ((UC_X86_REG_EBX, 0x1111), (UC_X86_REG_EBP, 0x2222), (UC_X86_REG_ESI, 0x3333),
                 (UC_X86_REG_EDI, 0x4444), (UC_X86_REG_EAX, 0x5555)):
        uc.reg_write(r, v)
    uc.emu_start(va, 0x400FFF)
    regs = [uc.reg_read(r) for r in (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX,
                                     UC_X86_REG_ESP, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI)]
    return regs, uc.reg_read(UC_X86_REG_FPSW), uc.reg_read(UC_X86_REG_FPTAG), bytes(uc.mem_read(0x10000, 0x2000))


def main():
    if not os.path.exists(LIFT):
        sys.exit("FAIL: build recomp_lift first: cmake --build --preset release --target recomp_lift")
    code, addrs = build_image()
    with tempfile.TemporaryDirectory() as td:
        exe = os.path.join(td, "t.exe")
        open(exe, "wb").write(pe(code))
        os.makedirs(td + "/sym")
        for f in ("functions.tsv", "imports.tsv", "exports.tsv", "jumptables.tsv"):
            open(td + "/sym/" + f, "w").close()
        open(td + "/m.manifest", "w").close()
        r = subprocess.run([LIFT, "--exe", exe, "--symbols", td + "/sym", "--manifest", td + "/m.manifest",
                            "--out", td + "/gen"], capture_output=True, text=True)
        if r.returncode:
            sys.exit("FAIL: lift\n" + r.stdout + r.stderr)
        gen = open(td + "/gen/gen_000.cpp").read()
        folds = gen.count("folded into the FISTP")
        harness = HARNESS.replace("FUNCS_HERE", "\n  ".join(f"F({a:08X})" for a in addrs.values()))
        open(td + "/h.cpp", "w").write(harness)
        lib = os.path.join(BUILD, "swarc")
        exe_h = td + "/h"
        cmd = ["c++", "-std=gnu++20", "-O1", "-arch", "arm64", "-fno-strict-aliasing", "-I" + os.path.join(ROOT, "SwARc/src"),
               "-I" + td + "/gen", td + "/h.cpp", "-o", exe_h, "-L" + lib, "-lrecomp_x87", "-lrecomp_base",
               "-lrecomp_x86", "-lrecomp_log", "-Wl,-rpath," + lib]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            sys.exit("FAIL: compile\n" + r.stderr[-3000:])
        rnd = random.Random(7)
        fails = 0
        checks = 0
        specials = [0, 1, 0xFFFFFFFFFFFFFFFF, 0x8000000000000000, 0x7FFFFFFFFFFFFFFF, 0x7FF8000000000000,
                    0x3F8000003F800000, 0x7F8000007F800000, 0x0000000100000001]
        for name, va in addrs.items():
            for trial in range(60):
                mem = bytearray(rnd.randbytes(0x2000))
                for off in range(0, 0x80, 8):  # specials in the copied areas
                    if rnd.random() < 0.4:
                        struct.pack_into("<Q", mem, off, rnd.choice(specials))
                        struct.pack_into("<Q", mem, 0x1000 + off, rnd.choice(specials))
                cw = 0x37F  # Unicorn (QEMU) ignores the precision control, so only the default
                for k in range(0x20, 0x30, 4):  # floats for in_fp_run: usually finite
                    struct.pack_into("<f", mem, k, rnd.uniform(-1e3, 1e3))
                want = unicorn_run(code, va, bytes(mem), cw)
                p = subprocess.run([exe_h, f"{va:X}", f"{cw:X}"], input=bytes(mem), capture_output=True)
                if p.returncode:
                    sys.exit(f"FAIL: harness {name}: rc {p.returncode} {p.stdout[:100]!r}")
                out = p.stdout
                regs = list(struct.unpack_from("<8I", out, 0))
                sw, tw = struct.unpack_from("<II", out, 32)
                got_mem = out[40:40 + 0x2000]
                checks += 1
                # Status word: C1 (0x200) and sticky exceptions are not compared; Unicorn's tag
                # word is the full one, ours too.
                bad = []
                if regs != want[0]:
                    bad.append(f"regs {regs} vs {want[0]}")
                if (sw & ~0x23F) != (want[1] & ~0x23F):  # but C1 and the sticky exceptions (QEMU sets no PE)
                    bad.append(f"sw {sw:04X} vs {want[1]:04X}")
                if tw != 0xFFFF:  # every function leaves the stack empty (Unicorn's tag word starts unset)
                    bad.append(f"tags {tw:04X}, expected all empty")
                if got_mem != want[3]:
                    d = next(i for i in range(0x2000) if got_mem[i] != want[3][i])
                    bad.append(f"memory differs at +{d:X}")
                if bad:
                    fails += 1
                    if fails <= 10:
                        print(f"FAIL {name} cw={cw:X}: " + "; ".join(bad))
        print(f"{checks} checks, {fails} failures, {folds} FILD/FISTP folds in the lifted code")
        if folds < 8 or fails:
            sys.exit(1)
        print("PASS")


if __name__ == "__main__":
    main()
