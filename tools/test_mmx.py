#!/usr/bin/env python3
"""Check the MMX helpers used by lifted 2dintmmx.dll against Unicorn."""
import ctypes
import os
import random
import subprocess
import tempfile

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = r'''
#include "x86/mmx.h"
using namespace recomp::mmx;
extern "C" {
uint64_t addw(uint64_t a, uint64_t b) { return AddW(a, b); }
uint64_t mullw(uint64_t a, uint64_t b) { return MulLW(a, b); }
uint64_t mulhw(uint64_t a, uint64_t b) { return MulHW(a, b); }
uint64_t packuswb(uint64_t a, uint64_t b) { return PackUSWB(a, b); }
uint64_t punpcklbw(uint64_t a, uint64_t b) { return UnpackLBW(a, b); }
uint64_t punpcklwd(uint64_t a, uint64_t b) { return UnpackLWD(a, b); }
uint64_t psllw(uint64_t a, uint64_t b) { return ShiftLeftW(a, b); }
uint64_t psrlw(uint64_t a, uint64_t b) { return ShiftRightW(a, b); }
}
'''
CODE = 0x1000
DATA = 0x2000


def uc_run(insn, mm0=0, mm1=0, eax=0, ebx=0, mem=None):
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(CODE, 0x1000)
    uc.mem_map(DATA, 0x1000)
    uc.mem_write(DATA, mm0.to_bytes(8, "little") + mm1.to_bytes(8, "little"))
    if mem is not None:
        uc.mem_write(DATA, mem)
    uc.mem_write(CODE, insn)
    uc.reg_write(UC_X86_REG_EAX, eax)
    uc.reg_write(UC_X86_REG_EBX, ebx)
    uc.emu_start(CODE, CODE + len(insn))
    return bytes(uc.mem_read(DATA, 24))


def main():
    rnd = random.Random(12345)
    edges = [0, 1, 0x7FFF7FFF7FFF7FFF, 0x8000800080008000,
             0x00FF00FF00FF00FF, 0xFFFF0000FFFF0000, 0x123456789ABCDEF0]
    with tempfile.TemporaryDirectory() as td:
        cpp = os.path.join(td, "ref.cpp")
        dylib = os.path.join(td, "ref.dylib")
        with open(cpp, "w") as f:
            f.write(SRC)
        subprocess.run(["clang++", "-std=c++20", "-O2", "-shared", "-fPIC",
                        "-I", os.path.join(ROOT, "SwARc", "src"), cpp, "-o", dylib],
                       check=True)
        lib = ctypes.CDLL(dylib)
        for name in ("addw", "mullw", "mulhw", "packuswb", "punpcklbw",
                     "punpcklwd", "psllw", "psrlw"):
            getattr(lib, name).argtypes = [ctypes.c_uint64, ctypes.c_uint64]
            getattr(lib, name).restype = ctypes.c_uint64

        checks = 0
        # Load operands into mm0/mm1 and store mm0 back through memory:
        # movq mm0,[eax]; movq mm1,[eax+8]; <op>; movq [eax+16],mm0; emms
        prefix = bytes.fromhex("0f6f00 0f6f4808")
        suffix = bytes.fromhex("0f7f4010 0f77")
        for _ in range(300):
            a = rnd.choice(edges) if rnd.random() < .15 else rnd.getrandbits(64)
            b = rnd.choice(edges) if rnd.random() < .15 else rnd.getrandbits(64)
            cases = [
                (bytes.fromhex("0ffdc1"), lib.addw(a, b)),
                (bytes.fromhex("0fd5c1"), lib.mullw(a, b)),
                (bytes.fromhex("0fe5c1"), lib.mulhw(a, b)),
                (bytes.fromhex("0f67c1"), lib.packuswb(a, b)),
                (bytes.fromhex("0f60c1"), lib.punpcklbw(a, b)),
                (bytes.fromhex("0f61c1"), lib.punpcklwd(a, b)),
                (bytes.fromhex("0fd1c1"), lib.psrlw(a, b)),
                (bytes.fromhex("0ff1c1"), lib.psllw(a, b)),
                (bytes.fromhex("0fdbc1"), a & b),
                (bytes.fromhex("0febc1"), a | b),
                (bytes.fromhex("0fefc1"), a ^ b),
            ]
            for op, want in cases:
                out = uc_run(prefix + op + suffix, a, b, eax=DATA)
                got = int.from_bytes(out[16:24], "little")
                if got != want:
                    raise SystemExit(f"FAIL {op.hex()} a={a:016x} b={b:016x}: "
                                     f"unicorn={got:016x} lifted={want:016x}")
                checks += 1

        shift_prefix = bytes.fromhex("0f6f00")
        shift_suffix = bytes.fromhex("0f7f4008 0f77")
        for _ in range(100):
            a = rnd.getrandbits(64)
            for imm in (0, 1, 7, 15, 16, 31, 255):
                for op, fn in ((bytes([0x0f, 0x71, 0xd0, imm]), lib.psrlw),
                               (bytes([0x0f, 0x71, 0xf0, imm]), lib.psllw)):
                    out = uc_run(shift_prefix + op + shift_suffix, a, 0, eax=DATA)
                    got = int.from_bytes(out[8:16], "little")
                    want = fn(a, imm)
                    if got != want:
                        raise SystemExit(f"FAIL {op.hex()} a={a:016x}: "
                                         f"unicorn={got:016x} lifted={want:016x}")
                    checks += 1

            # movd: xmm/mm zero-extension, store low dword, and movq reg copy.
            out = uc_run(bytes.fromhex("0f6e00 0f7f4008 0f77"), a, 0, eax=DATA)
            assert int.from_bytes(out[8:16], "little") == (a & 0xFFFFFFFF)
            out = uc_run(bytes.fromhex("0f6f08 0f6fc1 0f7f4010 0f77"), a, 0,
                         eax=DATA)
            assert int.from_bytes(out[16:24], "little") == a
            out = uc_run(bytes.fromhex("0f6f00 0f7e4008 0f77"), a, 0, eax=DATA)
            assert int.from_bytes(out[8:12], "little") == (a & 0xFFFFFFFF)
            # movd ebx, mm0: read ebx after emulation
            uc = Uc(UC_ARCH_X86, UC_MODE_32)
            uc.mem_map(CODE, 0x1000)
            uc.mem_map(DATA, 0x1000)
            uc.mem_write(DATA, a.to_bytes(8, "little"))
            code = bytes.fromhex("0f6f00 0f7ec3 0f77")
            uc.mem_write(CODE, code)
            uc.reg_write(UC_X86_REG_EAX, DATA)
            uc.emu_start(CODE, CODE + len(code))
            assert uc.reg_read(UC_X86_REG_EBX) == (a & 0xFFFFFFFF)
            checks += 5

        # The lifted generated source must contain no MMX unimplemented site.
        report = open(os.path.join(ROOT, "generated", "lift_report.txt")).read()
        for m in ("movd", "movq", "packuswb", "paddw", "pand", "pmulhw",
                  "pmullw", "por", "psllw", "psrlw", "punpcklbw", "punpcklwd",
                  "pxor", "emms"):
            if any(line.strip().startswith(m + " ") for line in report.splitlines()):
                raise SystemExit(f"FAIL: {m} still unimplemented in lift report")
        print(f"OK: {checks} MMX checks against Unicorn, no MMX sites left unimplemented")


if __name__ == "__main__":
    main()
